import json

from app.extensions import db
from app.models.user import utcnow


class Assessment(db.Model):
    __tablename__ = "assessments"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                           nullable=False, index=True)
    exercise_id = db.Column(db.Integer, db.ForeignKey("exercises.id", ondelete="RESTRICT"),
                            nullable=False, index=True)
    score = db.Column(db.Integer)  # None when too little could be assessed
    status = db.Column(db.String(20), nullable=False)  # complete | partial
    report_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    patient = db.relationship("User", foreign_keys=[patient_id])
    exercise = db.relationship("Exercise")
    images = db.relationship(
        "AssessmentImage", back_populates="assessment",
        cascade="all, delete-orphan", order_by="AssessmentImage.id")

    @property
    def report(self):
        return json.loads(self.report_json)


class AssessmentImage(db.Model):
    __tablename__ = "assessment_images"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"),
                              nullable=False, index=True)
    stored_filename = db.Column(db.String(255), nullable=False)  # private_uploads/assessments/
    view = db.Column(db.String(20), nullable=False)
    quality_ok = db.Column(db.Boolean, nullable=False, default=True)
    pose_detected = db.Column(db.Boolean, nullable=False, default=True)
    notes = db.Column(db.String(500))

    assessment = db.relationship("Assessment", back_populates="images")