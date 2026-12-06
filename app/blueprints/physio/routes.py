from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user

from app.blueprints.physio import bp
from app.extensions import db
from app.forms import CsrfForm
from app.models import REQUEST_PENDING, Connection, ConnectionRequest
from app.services import connections
from app.services.permissions import approved_physio_required
from app.blueprints.physio.forms import AssignmentForm
from app.models import ASSIGNMENT_ACTIVE, ASSIGNMENT_WITHDRAWN, Exercise, ExerciseAssignment,Assessment, User
from app.services.permissions import physio_can_access_patient

@bp.route("/dashboard")
@approved_physio_required
def dashboard():
    pending_count = ConnectionRequest.query.filter_by(
        physio_id=current_user.id, status=REQUEST_PENDING).count()
    patient_count = Connection.query.filter_by(physio_id=current_user.id).count()
    return render_template(
        "physio/dashboard.html", pending_count=pending_count, patient_count=patient_count)


@bp.route("/requests")
@approved_physio_required
def requests():
    items = (
        ConnectionRequest.query.filter_by(physio_id=current_user.id, status=REQUEST_PENDING)
        .order_by(ConnectionRequest.created_at).all()
    )
    return render_template("physio/requests.html", requests=items, form=CsrfForm())


def _respond(request_id, accept):
    if not CsrfForm().validate_on_submit():
        abort(400)
    # Filtering by physio_id means a physiotherapist can never answer someone else's request.
    conn_request = ConnectionRequest.query.filter_by(
        id=request_id, physio_id=current_user.id).first()
    if conn_request is None:
        abort(404)
    name = conn_request.patient.full_name
    try:
        connections.respond_to_request(conn_request, accept)
    except connections.ConnectionRuleError as exc:
        flash(str(exc), "danger")
    else:
        flash(f"Request from {name} {'accepted' if accept else 'declined'}.", "success")
    return redirect(url_for("physio.requests"))


@bp.route("/requests/<int:request_id>/accept", methods=["POST"])
@approved_physio_required
def accept_request(request_id):
    return _respond(request_id, True)


@bp.route("/requests/<int:request_id>/reject", methods=["POST"])
@approved_physio_required
def reject_request(request_id):
    return _respond(request_id, False)


@bp.route("/patients")
@approved_physio_required
def patients():
    items = (
        Connection.query.filter_by(physio_id=current_user.id)
        .order_by(Connection.created_at.desc()).all()
    )
    return render_template("physio/patients.html", connections=items)
def _own_patient_or_404(patient_id):
    if not physio_can_access_patient(current_user.id, patient_id):
        abort(404)
    return db.session.get(User, patient_id)


@bp.route("/patients/<int:patient_id>", methods=["GET", "POST"])
@approved_physio_required
def patient_detail(patient_id):
    patient = _own_patient_or_404(patient_id)
    form = AssignmentForm()
    form.exercise_id.choices = [(e.id, f"{e.name} ({e.category.name})")
                                for e in Exercise.query.order_by(Exercise.id)]
    if form.validate_on_submit():
        db.session.add(ExerciseAssignment(
            patient_id=patient.id, physio_id=current_user.id,
            exercise_id=form.exercise_id.data, repetitions=form.repetitions.data,
            frequency=form.frequency.data,
            instructions=(form.instructions.data or "").strip() or None))
        db.session.commit()
        flash("Exercise assigned.", "success")
        return redirect(url_for("physio.patient_detail", patient_id=patient.id))
    assignments = (ExerciseAssignment.query
                   .filter_by(patient_id=patient.id, physio_id=current_user.id)
                   .order_by(ExerciseAssignment.created_at.desc()).all())
    assessments = (Assessment.query.filter_by(patient_id=patient.id)
                   .order_by(Assessment.created_at.desc(), Assessment.id.desc()).all())
    return render_template("physio/patient_detail.html", patient=patient, form=form,
                           assignments=assignments, assessments=assessments, csrf=CsrfForm())

@bp.route("/assignments/<int:assignment_id>/withdraw", methods=["POST"])
@approved_physio_required
def withdraw_assignment(assignment_id):
    if not CsrfForm().validate_on_submit():
        abort(400)
    a = ExerciseAssignment.query.filter_by(id=assignment_id, physio_id=current_user.id).first()
    if a is None:
        abort(404)
    a.status = ASSIGNMENT_WITHDRAWN
    db.session.commit()
    flash("Assignment withdrawn.", "success")
    return redirect(url_for("physio.patient_detail", patient_id=a.patient_id))