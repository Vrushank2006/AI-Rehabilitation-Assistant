"""Admin management of categories, exercises and demonstration images."""
import re

from flask import abort, current_app, flash, redirect, render_template, url_for
from sqlalchemy.exc import IntegrityError

from app.blueprints.admin import bp
from app.blueprints.admin.forms import CategoryForm, CsrfForm, ExerciseForm, MediaForm
from app.extensions import db
from app.models import (
    EXERCISE_VIEWS, ROLE_ADMIN, VIEW_KEYS, Category, Exercise, ExerciseMedia,ExerciseAssignment,Assessment,
)
from app.services.permissions import role_required
from app.services.uploads import UploadError, delete_private_file, save_private_file

TEXT_FIELDS = (
    "description", "starting_position", "instructions",
    "correct_posture", "common_mistakes", "precautions",
)


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug[:80] or "item"


def unique_slug(model, base, exclude_id=None):
    slug, n = base, 2
    while True:
        query = model.query.filter_by(slug=slug)
        if exclude_id:
            query = query.filter(model.id != exclude_id)
        if query.first() is None:
            return slug
        slug = f"{base}-{n}"
        n += 1


def _flash_form_errors(form):
    for errors in form.errors.values():
        for error in errors:
            flash(error, "danger")


def exercise_blockers(exercise):
    blockers = []
    if ExerciseAssignment.query.filter_by(exercise_id=exercise.id).count():
        blockers.append("it has been assigned to patients")
    if Assessment.query.filter_by(exercise_id=exercise.id).count():
        blockers.append("patients have assessments for it")
    return blockers
# ---------- Categories ----------

@bp.route("/categories")
@role_required(ROLE_ADMIN)
def categories():
    items = Category.query.order_by(Category.id).all()
    return render_template("admin/categories.html", categories=items, form=CsrfForm())


@bp.route("/categories/new", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def category_new():
    form = CategoryForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        category = Category(
            name=name, slug=unique_slug(Category, slugify(name)),
            description=(form.description.data or "").strip() or None)
        db.session.add(category)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That category could not be saved (duplicate name).", "danger")
        else:
            flash(f"Category '{category.name}' created.", "success")
            return redirect(url_for("admin.categories"))
    return render_template("admin/category_form.html", form=form, category=None)


@bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def category_edit(category_id):
    category = db.session.get(Category, category_id)
    if category is None:
        abort(404)
    form = CategoryForm(obj=category, obj_id=category.id)
    if form.validate_on_submit():
        category.name = form.name.data.strip()  # slug stays stable so links keep working
        category.description = (form.description.data or "").strip() or None
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That category could not be saved (duplicate name).", "danger")
        else:
            flash("Category updated.", "success")
            return redirect(url_for("admin.categories"))
    return render_template("admin/category_form.html", form=form, category=category)


@bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@role_required(ROLE_ADMIN)
def category_delete(category_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    category = db.session.get(Category, category_id)
    if category is None:
        abort(404)
    if category.exercises:
        flash("This category still contains exercises. Move or delete them first.", "danger")
        return redirect(url_for("admin.categories"))
    db.session.delete(category)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("This category is still in use and cannot be deleted.", "danger")
    else:
        flash("Category deleted.", "success")
    return redirect(url_for("admin.categories"))


# ---------- Exercises ----------

def _category_choices():
    return [(c.id, c.name) for c in Category.query.order_by(Category.id)]


def _apply_exercise_form(exercise, form):
    exercise.category_id = form.category_id.data
    exercise.name = form.name.data.strip()
    for field in TEXT_FIELDS:
        setattr(exercise, field, getattr(form, field).data.strip())
    exercise.rule_key = (form.rule_key.data or "").strip() or None


@bp.route("/exercises")
@role_required(ROLE_ADMIN)
def exercises():
    items = Exercise.query.join(Category).order_by(Category.id, Exercise.id).all()
    return render_template("admin/exercises.html", exercises=items, form=CsrfForm())


@bp.route("/exercises/new", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def exercise_new():
    form = ExerciseForm()
    form.category_id.choices = _category_choices()
    if not form.category_id.choices:
        flash("Create a category before adding exercises.", "warning")
        return redirect(url_for("admin.category_new"))
    if form.validate_on_submit():
        exercise = Exercise()
        _apply_exercise_form(exercise, form)
        exercise.slug = unique_slug(Exercise, slugify(exercise.name))
        db.session.add(exercise)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That exercise could not be saved (duplicate name).", "danger")
        else:
            flash("Exercise created. You can now add demonstration images.", "success")
            return redirect(url_for("admin.exercise_media", exercise_id=exercise.id))
    return render_template("admin/exercise_form.html", form=form, exercise=None)


@bp.route("/exercises/<int:exercise_id>/edit", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def exercise_edit(exercise_id):
    exercise = db.session.get(Exercise, exercise_id)
    if exercise is None:
        abort(404)
    form = ExerciseForm(obj=exercise, obj_id=exercise.id)
    form.category_id.choices = _category_choices()
    if form.validate_on_submit():
        _apply_exercise_form(exercise, form)  # slug stays stable
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That exercise could not be saved (duplicate name).", "danger")
        else:
            flash("Exercise updated.", "success")
            return redirect(url_for("admin.exercises"))
    return render_template("admin/exercise_form.html", form=form, exercise=exercise)


@bp.route("/exercises/<int:exercise_id>/delete", methods=["POST"])
@role_required(ROLE_ADMIN)
def exercise_delete(exercise_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    exercise = db.session.get(Exercise, exercise_id)
    if exercise is None:
        abort(404)
    blockers = exercise_blockers(exercise)
    if blockers:
        flash("Cannot delete: " + "; ".join(blockers), "danger")
        return redirect(url_for("admin.exercises"))

    filenames = [m.filename for m in exercise.media]
    name = exercise.name
    db.session.delete(exercise)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("This exercise is still in use and cannot be deleted.", "danger")
        return redirect(url_for("admin.exercises"))
    for filename in filenames:
        delete_private_file(current_app.config["EXERCISE_MEDIA_DIR"], filename)
    flash(f"Exercise '{name}' deleted.", "success")
    return redirect(url_for("admin.exercises"))


# ---------- Demonstration images ----------

@bp.route("/exercises/<int:exercise_id>/media")
@role_required(ROLE_ADMIN)
def exercise_media(exercise_id):
    exercise = db.session.get(Exercise, exercise_id)
    if exercise is None:
        abort(404)
    return render_template(
        "admin/exercise_media.html",
        exercise=exercise, views=EXERCISE_VIEWS, media=exercise.media_by_view,
        form=CsrfForm(),
    )


@bp.route("/exercises/<int:exercise_id>/media/<view>", methods=["POST"])
@role_required(ROLE_ADMIN)
def media_save(exercise_id, view):
    if view not in VIEW_KEYS:
        abort(404)
    exercise = db.session.get(Exercise, exercise_id)
    if exercise is None:
        abort(404)
    back = redirect(url_for("admin.exercise_media", exercise_id=exercise.id))

    form = MediaForm()
    if not form.validate_on_submit():
        _flash_form_errors(form)
        return back

    existing = ExerciseMedia.query.filter_by(exercise_id=exercise.id, view=view).first()
    upload = form.image.data
    has_file = bool(upload and getattr(upload, "filename", ""))
    if existing is None and not has_file:
        flash("Choose an image to upload for this view.", "danger")
        return back

    directory = current_app.config["EXERCISE_MEDIA_DIR"]
    new_name = None
    if has_file:
        try:
            new_name = save_private_file(
                upload, directory, current_app.config["ALLOWED_IMAGE_EXTENSIONS"])
        except UploadError as exc:
            flash(str(exc), "danger")
            return back

    old_name = None
    if existing is None:
        existing = ExerciseMedia(exercise_id=exercise.id, view=view, filename=new_name)
        db.session.add(existing)
    elif new_name:
        old_name = existing.filename
        existing.filename = new_name
    existing.alt_text = (form.alt_text.data or "").strip() or None
    existing.attribution = form.attribution.data.strip()

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        if new_name:
            delete_private_file(directory, new_name)
        raise
    if old_name:
        delete_private_file(directory, old_name)
    flash("Image saved." if has_file else "Image details updated.", "success")
    return back


@bp.route("/exercises/<int:exercise_id>/media/<view>/delete", methods=["POST"])
@role_required(ROLE_ADMIN)
def media_delete(exercise_id, view):
    if view not in VIEW_KEYS:
        abort(404)
    if not CsrfForm().validate_on_submit():
        abort(400)
    media = ExerciseMedia.query.filter_by(exercise_id=exercise_id, view=view).first()
    if media is None:
        abort(404)
    filename = media.filename
    db.session.delete(media)
    db.session.commit()
    delete_private_file(current_app.config["EXERCISE_MEDIA_DIR"], filename)
    flash("Image removed. That view will show as not available.", "success")
    return redirect(url_for("admin.exercise_media", exercise_id=exercise_id))