from urllib.parse import urlparse

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.blueprints.auth import bp
from app.blueprints.auth.forms import LoginForm, PatientRegistrationForm, PhysioRegistrationForm
from app.extensions import db
from app.models import (
    PatientProfile, PhysioProfile, ROLE_ADMIN, ROLE_PATIENT, ROLE_PHYSIO,
    STATUS_APPROVED, STATUS_PENDING, STATUS_REJECTED, User,
)
from app.services.uploads import (
    UploadError, delete_private_file, save_private_file,
)

DASHBOARD_BY_ROLE = {
    ROLE_PATIENT: "patient.dashboard",
    ROLE_PHYSIO: "physio.dashboard",
    ROLE_ADMIN: "admin.dashboard",
}


def _is_safe_next(target):
    """Only allow redirects to paths on this site (prevents open redirects)."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return False
    if "\\" in target:
        return False
    parts = urlparse(target)
    return not parts.scheme and not parts.netloc


@bp.route("/dashboard")
@login_required
def dashboard():
    return redirect(url_for(DASHBOARD_BY_ROLE[current_user.role]))


@bp.route("/register")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    return render_template("auth/register_choice.html")


@bp.route("/register/patient", methods=["GET", "POST"])
def register_patient():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    form = PatientRegistrationForm()
    if form.validate_on_submit():
        user = User(
            email=form.email.data,
            full_name=form.full_name.data.strip(),
            role=ROLE_PATIENT,
        )
        user.set_password(form.password.data)
        user.patient_profile = PatientProfile(
            age=form.age.data,
            gender=form.gender.data or None,
            category_interest=form.category_interest.data or None,
            description=(form.description.data or "").strip() or None,
        )
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.email.errors.append("An account with this email already exists.")
        else:
            login_user(user)
            flash("Welcome to RehabAI! Your account has been created.", "success")
            return redirect(url_for("auth.dashboard"))
    return render_template("auth/register_patient.html", form=form)


@bp.route("/register/physio", methods=["GET", "POST"])
def register_physio():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    form = PhysioRegistrationForm()
    if form.validate_on_submit():
        directory = current_app.config["QUALIFICATION_UPLOAD_DIR"]
        try:
            stored_name = save_private_file(
                form.document.data, directory,
                current_app.config["ALLOWED_DOCUMENT_EXTENSIONS"],
            )
        except UploadError as exc:
            form.document.errors = list(form.document.errors) + [str(exc)]
            return render_template("auth/register_physio.html", form=form)

        user = User(
            email=form.email.data,
            full_name=form.full_name.data.strip(),
            role=ROLE_PHYSIO,
        )
        user.set_password(form.password.data)
        user.physio_profile = PhysioProfile(
            qualification=form.qualification.data.strip(),
            license_number=(form.license_number.data or "").strip() or None,
            specialization=(form.specialization.data or "").strip() or None,
            years_experience=form.years_experience.data,
            bio=(form.bio.data or "").strip() or None,
            qualification_document=stored_name,
            approval_status=STATUS_PENDING,
        )
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            delete_private_file(directory, stored_name)
            form.email.errors.append("An account with this email already exists.")
        except Exception:
            db.session.rollback()
            delete_private_file(directory, stored_name)
            raise
        else:
            flash(
                "Application submitted. An administrator will review your "
                "qualifications. You can log in once you are approved.",
                "success",
            )
            return redirect(url_for("auth.login"))
    return render_template("auth/register_physio.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(form.password.data):
            flash("Invalid email or password.", "danger")
        elif not user.active:
            flash("This account has been deactivated. Please contact an administrator.", "danger")
        elif user.is_physio and user.physio_profile.approval_status == STATUS_PENDING:
            flash("Your application is still awaiting administrator approval.", "warning")
        elif user.is_physio and user.physio_profile.approval_status == STATUS_REJECTED:
            flash("Your application was not approved. Please contact an administrator.", "danger")
        else:
            login_user(user)
            target = request.args.get("next")
            if _is_safe_next(target):
                return redirect(target)
            return redirect(url_for("auth.dashboard"))
    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))