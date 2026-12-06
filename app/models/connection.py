"""Patient-physiotherapist connection models."""
from sqlalchemy.orm import validates

from app.extensions import db
from app.models.user import utcnow

REQUEST_PENDING = "pending"
REQUEST_ACCEPTED = "accepted"
REQUEST_REJECTED = "rejected"
REQUEST_CANCELLED = "cancelled"
REQUEST_STATUSES = (REQUEST_PENDING, REQUEST_ACCEPTED, REQUEST_REJECTED, REQUEST_CANCELLED)

SOURCE_REQUEST = "request"
SOURCE_INVITATION = "invitation"


class ConnectionRequest(db.Model):
    __tablename__ = "connection_requests"
    __table_args__ = (
        # A patient may have at most one pending request at a time.
        db.Index(
            "uq_one_pending_request_per_patient", "patient_id", unique=True,
            sqlite_where=db.text("status = 'pending'"),
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True)
    physio_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default=REQUEST_PENDING, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    responded_at = db.Column(db.DateTime)

    patient = db.relationship("User", foreign_keys=[patient_id])
    physio = db.relationship("User", foreign_keys=[physio_id])

    @validates("status")
    def _validate_status(self, key, value):
        if value not in REQUEST_STATUSES:
            raise ValueError(f"Invalid request status: {value!r}")
        return value


class Connection(db.Model):
    """An established link. Unique patient_id = one physiotherapist at a time."""
    __tablename__ = "connections"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True, nullable=False)
    physio_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True)
    source = db.Column(db.String(20), nullable=False, default=SOURCE_REQUEST)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    patient = db.relationship("User", foreign_keys=[patient_id])
    physio = db.relationship("User", foreign_keys=[physio_id])

    @validates("source")
    def _validate_source(self, key, value):
        if value not in (SOURCE_REQUEST, SOURCE_INVITATION):
            raise ValueError(f"Invalid connection source: {value!r}")
        return value