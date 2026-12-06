import json

from flask import (
    abort, current_app, flash, render_template, redirect, request,
    send_from_directory, url_for,
)
from flask_login import current_user, login_required

from app.blueprints.assessment import bp
from app.extensions import db
from app.forms import CsrfForm, FeedbackForm
from app.models import (
    EXERCISE_VIEWS, ROLE_PATIENT, VIEW_KEYS, Assessment, AssessmentImage, Exercise, Feedback,
)
from app.services.permissions import (
    approved_physio_required, can_view_assessment, role_required,
)
from app.services.pose.detector import PoseEngineError
from app.services.pose.report import build_assessment
from app.services.pose.rules import get_rule_set, supported_views
from app.services.pose.rules.base import VIEW_LABELS
from app.services.uploads import (
    UploadError, delete_private_file, resolve_private_path, save_private_file,
    validate_upload,
)

MAX_IMAGES = 4


def _problems_from(report):
    problems = []
    for img in report["images"]:
        for issue in img["issues"]:
            problems.append(f"Image {img['index']} ({img['view_label']}): {issue}")
    for item in report["unassessed"]:
        problems.append(f"{item['label']}: {item['reason']}")
    return problems


@bp.route("/new", methods=["GET", "POST"])
@role_required(ROLE_PATIENT)
def new():
    exercises = [e for e in Exercise.query.order_by(Exercise.id).all() if get_rule_set(e.rule_key)]
    hints = {e.id: ", ".join(VIEW_LABELS[v] for v in supported_views(e.rule_key)) for e in exercises}
    form = CsrfForm()
    problems = []

    if request.method == "POST":
        if not form.validate_on_submit():
            abort(400)
        exercise = next((e for e in exercises
                         if e.id == request.form.get("exercise_id", type=int)), None)
        if exercise is None:
            problems.append("Please choose an exercise.")

        uploads = []
        for i in range(MAX_IMAGES):
            f = request.files.get(f"image_{i}")
            if f is None or not f.filename:
                continue
            view = request.form.get(f"view_{i}", "")
            if view not in VIEW_KEYS:
                problems.append(f"Image slot {i + 1}: choose which view the photo shows.")
                continue
            try:
                validate_upload(f, current_app.config["ALLOWED_IMAGE_EXTENSIONS"])
            except UploadError as exc:
                problems.append(f"Image slot {i + 1}: {exc}")
                continue
            data = f.read()
            f.stream.seek(0)
            uploads.append({"file": f, "view": view, "data": data})
        if not uploads and not problems:
            problems.append("Select at least one image.")

        if not problems:
            try:
                report = build_assessment(
                    exercise.rule_key, exercise.name,
                    [{"view": u["view"], "data": u["data"]} for u in uploads])
            except PoseEngineError:
                problems.append("The pose-analysis engine is not available on this server. "
                                "Please contact the administrator.")
            else:
                if report["status"] == "insufficient":
                    problems.append("There was not enough information to assess your posture. "
                                    "Please correct the following and upload again:")
                    problems.extend(_problems_from(report))
                else:
                    directory = current_app.config["ASSESSMENT_UPLOAD_DIR"]
                    saved = []
                    try:
                        assessment = Assessment(
                            patient_id=current_user.id, exercise_id=exercise.id,
                            score=report["score"], status=report["status"],
                            report_json=json.dumps(report))
                        for u, info in zip(uploads, report["images"]):
                            stored = save_private_file(
                                u["file"], directory, current_app.config["ALLOWED_IMAGE_EXTENSIONS"])
                            saved.append(stored)
                            assessment.images.append(AssessmentImage(
                                stored_filename=stored, view=u["view"],
                                quality_ok=info["ok"], pose_detected=info["pose_detected"],
                                notes="; ".join(info["issues"])[:500] or None))
                        db.session.add(assessment)
                        db.session.commit()
                    except Exception:
                        db.session.rollback()
                        for name in saved:
                            delete_private_file(directory, name)
                        raise
                    return redirect(url_for("assessment.view_report", assessment_id=assessment.id))

    return render_template(
        "assessment/new.html", exercises=exercises, hints=hints, views=EXERCISE_VIEWS,
        max_images=MAX_IMAGES, problems=problems, form=form)


@bp.route("/history")
@role_required(ROLE_PATIENT)
def history():
    items = (Assessment.query.filter_by(patient_id=current_user.id)
             .order_by(Assessment.created_at.desc(), Assessment.id.desc()).all())
    return render_template("assessment/history.html", assessments=items, form=CsrfForm())

def _get_viewable(assessment_id):
    assessment = db.session.get(Assessment, assessment_id)
    if assessment is None or not can_view_assessment(current_user, assessment):
        abort(404)  # 404 rather than 403 so existence is not revealed
    return assessment


@bp.route("/<int:assessment_id>")
@login_required
def view_report(assessment_id):
    assessment = _get_viewable(assessment_id)
    return render_template(
        "assessment/report.html", assessment=assessment, report=assessment.report,
        view_labels=dict(EXERCISE_VIEWS), references=assessment.exercise.media_by_view,
        feedback_form=FeedbackForm())


@bp.route("/<int:assessment_id>/image/<int:image_id>")
@login_required
def image(assessment_id, image_id):
    assessment = _get_viewable(assessment_id)
    img = AssessmentImage.query.filter_by(id=image_id, assessment_id=assessment.id).first_or_404()
    path = resolve_private_path(current_app.config["ASSESSMENT_UPLOAD_DIR"], img.stored_filename)
    if path is None:
        abort(404)
    response = send_from_directory(path.parent, path.name)
    response.headers["Cache-Control"] = "private, no-store"
    return response
@bp.route("/<int:assessment_id>/delete", methods=["POST"])
@role_required(ROLE_PATIENT)
def delete(assessment_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    # Filtering by patient_id means you can only delete your own assessments.
    assessment = Assessment.query.filter_by(
        id=assessment_id, patient_id=current_user.id).first()
    if assessment is None:
        abort(404)

    filenames = [img.stored_filename for img in assessment.images]
    db.session.delete(assessment)  # also removes the image rows
    db.session.commit()

    directory = current_app.config["ASSESSMENT_UPLOAD_DIR"]
    for name in filenames:
        delete_private_file(directory, name)
    flash("Assessment deleted.", "success")
    return redirect(url_for("assessment.history"))
@bp.route("/<int:assessment_id>/feedback", methods=["POST"])
@approved_physio_required
def add_feedback(assessment_id):
    # 404 unless this physiotherapist is connected to the report's patient.
    assessment = _get_viewable(assessment_id)
    form = FeedbackForm()
    if form.validate_on_submit():
        db.session.add(Feedback(
            assessment_id=assessment.id, physio_id=current_user.id,
            text=form.text.data.strip()))
        db.session.commit()
        flash("Feedback sent to the patient.", "success")
    else:
        flash("Feedback cannot be empty or longer than 2000 characters.", "danger")
    return redirect(url_for("assessment.view_report", assessment_id=assessment.id))