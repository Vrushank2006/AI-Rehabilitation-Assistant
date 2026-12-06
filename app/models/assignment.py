from sqlalchemy.orm import validates

from app.extensions import db
from app.models.user import utcnow

ASSIGNMENT_ACTIVE = "active"
ASSIGNMENT_WITHDRAWN = "withdrawn"


class ExerciseAssignment(db.Model):
    __tablename__ = "exercise_assignments"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                           nullable=False, index=True)
    physio_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                          nullable=False, index=True)
    exercise_id = db.Column(db.Integer, db.ForeignKey("exercises.id", ondelete="RESTRICT"),
                            nullable=False, index=True)
    repetitions = db.Column(db.Integer, nullable=False)
    frequency = db.Column(db.String(60), nullable=False)
    instructions = db.Column(db.String(1000))
    status = db.Column(db.String(20), nullable=False, default=ASSIGNMENT_ACTIVE)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    patient = db.relationship("User", foreign_keys=[patient_id])
    physio = db.relationship("User", foreign_keys=[physio_id])
    exercise = db.relationship("Exercise")
    completions = db.relationship(
        "CompletionLog", back_populates="assignment", cascade="all, delete-orphan",
        order_by="CompletionLog.completed_at.desc()")

    @validates("repetitions")
    def _validate_reps(self, key, value):
        if not 1 <= int(value) <= 100:
            raise ValueError("Repetitions must be between 1 and 100.")
        return int(value)

    @validates("status")
    def _validate_status(self, key, value):
        if value not in (ASSIGNMENT_ACTIVE, ASSIGNMENT_WITHDRAWN):
            raise ValueError("Invalid status.")
        return value


class CompletionLog(db.Model):
    """Patient's self-reported completion. It does not verify the exercise was done."""
    __tablename__ = "completion_logs"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("exercise_assignments.id",
                              ondelete="CASCADE"), nullable=False, index=True)
    completed_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    assignment = db.relationship("ExerciseAssignment", back_populates="completions")