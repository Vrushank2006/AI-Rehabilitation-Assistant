from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.blueprints.patient import bp
from app.forms import CsrfForm
from app.models import ASSIGNMENT_ACTIVE, ROLE_PATIENT, CompletionLog, ConnectionRequest, ExerciseAssignment, Assessment, Feedback
from app.services import connections
from app.services.permissions import role_required


@bp.route("/dashboard")
@role_required(ROLE_PATIENT)
def dashboard():
    recent_feedback = (
        Feedback.query.join(Assessment, Feedback.assessment_id == Assessment.id)
        .filter(Assessment.patient_id == current_user.id)
        .order_by(Feedback.created_at.desc()).limit(3).all())
    return render_template(
        "patient/dashboard.html",
        connection=connections.get_connection(current_user.id),
        pending=connections.get_pending_request(current_user.id),
        recent_feedback=recent_feedback,
    )


@bp.route("/physios")
@role_required(ROLE_PATIENT)
def find_physios():
    q = request.args.get("q", "").strip()[:100]
    page = request.args.get("page", 1, type=int)
    return render_template(
        "patient/physios.html",
        pagination=connections.search_physios(q, page), q=q,
        connection=connections.get_connection(current_user.id),
        pending=connections.get_pending_request(current_user.id),
    )


@bp.route("/physios/<int:physio_id>")
@role_required(ROLE_PATIENT)
def physio_profile(physio_id):
    physio = connections.get_approved_physio(physio_id)
    if physio is None:
        abort(404)
    return render_template(
        "patient/physio_profile.html",
        physio=physio, profile=physio.physio_profile,
        connection=connections.get_connection(current_user.id),
        pending=connections.get_pending_request(current_user.id),
        form=CsrfForm(),
    )


@bp.route("/physios/<int:physio_id>/request", methods=["POST"])
@role_required(ROLE_PATIENT)
def request_connection(physio_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    physio = connections.get_approved_physio(physio_id)
    if physio is None:
        abort(404)
    try:
        connections.send_request(current_user, physio)
    except connections.ConnectionRuleError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("patient.physio_profile", physio_id=physio_id))
    flash(f"Connection request sent to {physio.full_name}.", "success")
    return redirect(url_for("patient.my_physio"))


@bp.route("/requests/<int:request_id>/cancel", methods=["POST"])
@role_required(ROLE_PATIENT)
def cancel_request(request_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    conn_request = ConnectionRequest.query.filter_by(
        id=request_id, patient_id=current_user.id).first()
    if conn_request is None:
        abort(404)
    try:
        connections.cancel_request(conn_request)
    except connections.ConnectionRuleError as exc:
        flash(str(exc), "danger")
    else:
        flash("Request cancelled.", "success")
    return redirect(url_for("patient.my_physio"))


@bp.route("/my-physiotherapist")
@role_required(ROLE_PATIENT)
def my_physio():
    history = (
        ConnectionRequest.query.filter_by(patient_id=current_user.id)
        .order_by(ConnectionRequest.created_at.desc()).limit(5).all()
    )
    return render_template(
        "patient/my_physio.html",
        connection=connections.get_connection(current_user.id),
        pending=connections.get_pending_request(current_user.id),
        history=history, form=CsrfForm(),
    )
from app.extensions import db  # noqa: E402


@bp.route("/exercises")
@role_required(ROLE_PATIENT)
def assignments():
    items = (ExerciseAssignment.query
             .filter_by(patient_id=current_user.id, status=ASSIGNMENT_ACTIVE)
             .order_by(ExerciseAssignment.created_at.desc()).all())
    return render_template("patient/assignments.html", assignments=items, form=CsrfForm())


@bp.route("/assignments/<int:assignment_id>/complete", methods=["POST"])
@role_required(ROLE_PATIENT)
def complete_assignment(assignment_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    a = ExerciseAssignment.query.filter_by(
        id=assignment_id, patient_id=current_user.id, status=ASSIGNMENT_ACTIVE).first()
    if a is None:
        abort(404)
    db.session.add(CompletionLog(assignment_id=a.id))
    db.session.commit()
    flash("Marked as completed.", "success")
    return redirect(url_for("patient.assignments"))