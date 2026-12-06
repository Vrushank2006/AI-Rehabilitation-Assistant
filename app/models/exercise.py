"""Exercise library models."""
from datetime import datetime, timezone

from sqlalchemy.orm import validates

from app.extensions import db

# The four demonstration views required by the project.
EXERCISE_VIEWS = (
    ("front", "Front view"),
    ("side", "Side view"),
    ("back", "Back view"),
    ("angle45", "45-degree view"),
)
VIEW_KEYS = tuple(key for key, _ in EXERCISE_VIEWS)


def utcnow():
    return datetime.now(timezone.utc)


def split_lines(text):
    """Turn newline-separated text into a clean list of non-empty lines."""
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    # passive_deletes="all": SQLAlchemy never silently detaches exercises;
    # the database (ON DELETE RESTRICT) refuses to delete a category in use.
    exercises = db.relationship(
        "Exercise", back_populates="category", passive_deletes="all",
        order_by="Exercise.id",
    )

    def __repr__(self):
        return f"<Category {self.slug}>"


class Exercise(db.Model):
    __tablename__ = "exercises"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    name = db.Column(db.String(120), unique=True, nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    starting_position = db.Column(db.Text, nullable=False)
    # The next three are stored as one item per line.
    instructions = db.Column(db.Text, nullable=False)
    correct_posture = db.Column(db.Text, nullable=False)
    common_mistakes = db.Column(db.Text, nullable=False)
    precautions = db.Column(db.Text, nullable=False)
    # Identifies which posture-assessment rule set applies (used in Phase 7).
    rule_key = db.Column(db.String(60))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("Category", back_populates="exercises")
    media = db.relationship(
        "ExerciseMedia", back_populates="exercise",
        cascade="all, delete-orphan", order_by="ExerciseMedia.id",
    )

    @property
    def instruction_steps(self):
        return split_lines(self.instructions)

    @property
    def mistake_list(self):
        return split_lines(self.common_mistakes)

    @property
    def precaution_list(self):
        return split_lines(self.precautions)

    @property
    def posture_points(self):
        return split_lines(self.correct_posture)

    @property
    def media_by_view(self):
        return {m.view: m for m in self.media}

    def __repr__(self):
        return f"<Exercise {self.slug}>"


class ExerciseMedia(db.Model):
    __tablename__ = "exercise_media"
    __table_args__ = (
        db.UniqueConstraint("exercise_id", "view", name="uq_exercise_view"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exercise_id = db.Column(
        db.Integer, db.ForeignKey("exercises.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    view = db.Column(db.String(20), nullable=False)
    # File name inside app/static/media/exercises/ (reference images are public).
    filename = db.Column(db.String(255), nullable=False)
    alt_text = db.Column(db.String(200))
    attribution = db.Column(db.String(300))  # source / licence / credit
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    exercise = db.relationship("Exercise", back_populates="media")

    @validates("view")
    def _validate_view(self, key, value):
        if value not in VIEW_KEYS:
            raise ValueError(f"Invalid view: {value!r}")
        return value