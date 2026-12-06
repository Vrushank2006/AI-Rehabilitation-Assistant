"""User, patient profile and physiotherapist profile models."""
from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

ROLE_PATIENT = "patient"
ROLE_PHYSIO = "physio"
ROLE_ADMIN = "admin"
ROLES = (ROLE_PATIENT, ROLE_PHYSIO, ROLE_ADMIN)

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
APPROVAL_STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED)


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    patient_profile = db.relationship(
        "PatientProfile", back_populates="user", uselist=False,
        cascade="all, delete-orphan",
    )
    physio_profile = db.relationship(
        "PhysioProfile", back_populates="user", uselist=False,
        cascade="all, delete-orphan", foreign_keys="PhysioProfile.user_id",
    )

    @validates("email")
    def _normalise_email(self, key, value):
        value = (value or "").strip().lower()
        if not value:
            raise ValueError("Email is required.")
        return value

    @validates("role")
    def _validate_role(self, key, value):
        if value not in ROLES:
            raise ValueError(f"Invalid role: {value!r}")
        return value

    # Flask-Login uses is_active to decide whether an account may log in.
    @property
    def is_active(self):
        return bool(self.active)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_patient(self):
        return self.role == ROLE_PATIENT

    @property
    def is_physio(self):
        return self.role == ROLE_PHYSIO

    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    def __repr__(self):
        return f"<User {self.id} {self.email} ({self.role})>"


class PatientProfile(db.Model):
    __tablename__ = "patient_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True, nullable=False,
    )
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(30))
    category_interest = db.Column(db.String(50))
    description = db.Column(db.String(500))

    user = db.relationship("User", back_populates="patient_profile")

    @validates("age")
    def _validate_age(self, key, value):
        if value is None or not (1 <= int(value) <= 120):
            raise ValueError("Age must be between 1 and 120.")
        return int(value)


class PhysioProfile(db.Model):
    __tablename__ = "physio_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True, nullable=False,
    )
    qualification = db.Column(db.String(200), nullable=False)
    license_number = db.Column(db.String(80))
    specialization = db.Column(db.String(120))
    years_experience = db.Column(db.Integer)
    bio = db.Column(db.String(1000))

    # Stored file name only (random, server-generated). The file itself lives
    # in private_uploads/qualifications/ and is served only after permission checks.
    qualification_document = db.Column(db.String(255))

    approval_status = db.Column(
        db.String(20), nullable=False, default=STATUS_PENDING, index=True
    )
    rejection_reason = db.Column(db.String(500))
    reviewed_at = db.Column(db.DateTime)
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="physio_profile", foreign_keys=[user_id])
    reviewed_by = db.relationship("User", foreign_keys=[reviewed_by_id])

    @validates("approval_status")
    def _validate_status(self, key, value):
        if value not in APPROVAL_STATUSES:
            raise ValueError(f"Invalid approval status: {value!r}")
        return value

    @property
    def is_approved(self):
        return self.approval_status == STATUS_APPROVED