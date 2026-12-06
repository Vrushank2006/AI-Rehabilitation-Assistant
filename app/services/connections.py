"""Rules for connecting patients with physiotherapists (one at a time)."""
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    Connection, ConnectionRequest, PhysioProfile, REQUEST_ACCEPTED,
    REQUEST_CANCELLED, REQUEST_PENDING, REQUEST_REJECTED, ROLE_PHYSIO,
    SOURCE_REQUEST, STATUS_APPROVED, User,
)
from app.models.user import utcnow


class ConnectionRuleError(Exception):
    """A connection rule was broken; the message is safe to show to the user."""


def approved_physio_query():
    return (
        User.query.join(PhysioProfile, PhysioProfile.user_id == User.id)
        .filter(
            User.role == ROLE_PHYSIO,
            User.active.is_(True),
            PhysioProfile.approval_status == STATUS_APPROVED,
        )
    )


def get_approved_physio(user_id):
    return approved_physio_query().filter(User.id == user_id).first()


def search_physios(q, page=1, per_page=10):
    query = approved_physio_query()
    q = (q or "").strip()[:100]
    if q:
        pattern = f"%{q}%"
        query = query.filter(or_(
            User.full_name.ilike(pattern),
            PhysioProfile.specialization.ilike(pattern),
            PhysioProfile.qualification.ilike(pattern),
        ))
    return query.order_by(User.full_name).paginate(
        page=page, per_page=per_page, error_out=False)


def get_connection(patient_id):
    return Connection.query.filter_by(patient_id=patient_id).first()


def get_pending_request(patient_id):
    return ConnectionRequest.query.filter_by(
        patient_id=patient_id, status=REQUEST_PENDING).first()


def is_connected(physio_id, patient_id):
    return Connection.query.filter_by(
        physio_id=physio_id, patient_id=patient_id).first() is not None


def send_request(patient, physio):
    if get_approved_physio(physio.id) is None:
        raise ConnectionRuleError("This physiotherapist is not available.")
    if get_connection(patient.id):
        raise ConnectionRuleError("You are already connected to a physiotherapist.")
    if get_pending_request(patient.id):
        raise ConnectionRuleError(
            "You already have a pending request. Cancel it before sending another.")
    request = ConnectionRequest(patient_id=patient.id, physio_id=physio.id)
    db.session.add(request)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ConnectionRuleError("You already have a pending request.")
    return request


def cancel_request(request):
    if request.status != REQUEST_PENDING:
        raise ConnectionRuleError("This request is no longer pending.")
    request.status = REQUEST_CANCELLED
    request.responded_at = utcnow()
    db.session.commit()


def respond_to_request(request, accept):
    if request.status != REQUEST_PENDING:
        raise ConnectionRuleError("This request has already been answered.")

    if accept:
        if get_connection(request.patient_id):
            request.status = REQUEST_CANCELLED
            request.responded_at = utcnow()
            db.session.commit()
            raise ConnectionRuleError("This patient is already connected to a physiotherapist.")
        db.session.add(Connection(
            patient_id=request.patient_id, physio_id=request.physio_id,
            source=SOURCE_REQUEST))
        request.status = REQUEST_ACCEPTED
    else:
        request.status = REQUEST_REJECTED
    request.responded_at = utcnow()

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ConnectionRuleError("This patient is already connected to a physiotherapist.")
    return request