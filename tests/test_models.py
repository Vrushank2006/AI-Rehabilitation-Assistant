import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    PatientProfile, PhysioProfile, ROLE_ADMIN, ROLE_PATIENT, ROLE_PHYSIO,
    STATUS_PENDING, User,
)


def make_user(email="a@example.com", role=ROLE_PATIENT):
    user = User(email=email, full_name="Test User", role=role)
    user.set_password("correct-horse-battery")
    db.session.add(user)
    db.session.commit()
    return user


def test_password_is_hashed_and_verifiable(app):
    user = make_user()
    assert user.password_hash != "correct-horse-battery"
    assert user.check_password("correct-horse-battery")
    assert not user.check_password("wrong-password")


def test_email_is_normalised_to_lowercase(app):
    user = make_user(email="  MiXed@Example.COM ")
    assert user.email == "mixed@example.com"


def test_duplicate_email_rejected(app):
    make_user("dup@example.com")
    db.session.add(User(email="DUP@example.com", full_name="X",
                        role=ROLE_PATIENT, password_hash="x"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_invalid_role_rejected(app):
    with pytest.raises(ValueError):
        User(email="r@example.com", full_name="X", role="superuser")


def test_patient_age_validation(app):
    user = make_user()
    with pytest.raises(ValueError):
        PatientProfile(user_id=user.id, age=0)
    with pytest.raises(ValueError):
        PatientProfile(user_id=user.id, age=200)


def test_physio_profile_defaults_to_pending(app):
    user = make_user("p@example.com", ROLE_PHYSIO)
    profile = PhysioProfile(user_id=user.id, qualification="BPT")
    db.session.add(profile)
    db.session.commit()
    assert profile.approval_status == STATUS_PENDING
    assert not profile.is_approved


def test_one_profile_per_user(app):
    user = make_user()
    db.session.add(PatientProfile(user_id=user.id, age=30))
    db.session.commit()
    db.session.add(PatientProfile(user_id=user.id, age=31))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_deleting_user_removes_profile(app):
    user = make_user()
    db.session.add(PatientProfile(user_id=user.id, age=30))
    db.session.commit()
    db.session.delete(user)
    db.session.commit()
    assert PatientProfile.query.count() == 0


def test_create_admin_cli(app):
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["create-admin"],
        input="admin@example.com\nSite Admin\nlong-secure-pass\nlong-secure-pass\n",
    )
    assert result.exit_code == 0, result.output
    admin = User.query.filter_by(email="admin@example.com").one()
    assert admin.role == ROLE_ADMIN
    assert admin.check_password("long-secure-pass")


def test_create_admin_cli_rejects_short_password(app):
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["create-admin"],
        input="admin2@example.com\nSite Admin\nshort\nshort\n",
    )
    assert result.exit_code != 0
    assert User.query.count() == 0