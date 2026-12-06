from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import Length, Optional

from app.blueprints.admin import bp
from app.extensions import db
from app.models import (
    APPROVAL_STATUSES, PhysioProfile, ROLE_ADMIN, STATUS_APPROVED, STATUS_PENDING,
    STATUS_REJECTED, User,
)
from app.models.user import utcnow
from app.services.permissions import role_required


class ReviewForm(FlaskForm):
    """Carries the CSRF token (and an optional reason when rejecting)."""
    reason = StringField("Reason", validators=[Optional(), Length(max=500)])


@bp.route("/dashboard")
@role_required(ROLE_ADMIN)
def dashboard():
    stats = {
        "patients": User.query.filter_by(role="patient").count(),
        "physios": User.query.filter_by(role="physio").count(),
        "pending": PhysioProfile.query.filter_by(approval_status=STATUS_PENDING).count(),
    }
    return render_template("admin/dashboard.html", stats=stats)


@bp.route("/physios")
@role_required(ROLE_ADMIN)
def physio_applications():
    status = request.args.get("status", STATUS_PENDING)
    query = PhysioProfile.query.join(User, PhysioProfile.user_id == User.id)
    if status in APPROVAL_STATUSES:
        query = query.filter(PhysioProfile.approval_status == status)
    else:
        status = "all"
    profiles = query.order_by(PhysioProfile.created_at.desc()).all()
    return render_template(
        "admin/physio_applications.html",
        profiles=profiles, status=status, statuses=APPROVAL_STATUSES, form=ReviewForm(),
    )


def _review(profile_id, new_status):
    form = ReviewForm()
    if not form.validate_on_submit():
        abort(400)
    profile = db.session.get(PhysioProfile, profile_id)
    if profile is None:
        abort(404)
    profile.approval_status = new_status
    profile.reviewed_at = utcnow()
    profile.reviewed_by_id = current_user.id
    if new_status == STATUS_REJECTED:
        profile.rejection_reason = (form.reason.data or "").strip() or None
    else:
        profile.rejection_reason = None
    db.session.commit()
    flash(f"{profile.user.full_name}: application {new_status}.", "success")
    return redirect(url_for("admin.physio_applications", status=request.args.get("status", STATUS_PENDING)))


@bp.route("/physios/<int:profile_id>/approve", methods=["POST"])
@role_required(ROLE_ADMIN)
def approve_physio(profile_id):
    return _review(profile_id, STATUS_APPROVED)


@bp.route("/physios/<int:profile_id>/reject", methods=["POST"])
@role_required(ROLE_ADMIN)
def reject_physio(profile_id):
    return _review(profile_id, STATUS_REJECTED)