from app.extensions import db
from app.models.user import utcnow


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"),
                              nullable=False, index=True)
    physio_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                          nullable=False, index=True)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    physio = db.relationship("User", foreign_keys=[physio_id])
    assessment = db.relationship(
        "Assessment",
        backref=db.backref("feedback_items", cascade="all, delete-orphan",
                           order_by="Feedback.created_at"))