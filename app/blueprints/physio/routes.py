from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user

from app.blueprints.physio import bp
from app.extensions import db
from app.forms import CsrfForm
from app.models import REQUEST_PENDING, Connection, ConnectionRequest
from app.services import connections
from app.services.permissions import approved_physio_required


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