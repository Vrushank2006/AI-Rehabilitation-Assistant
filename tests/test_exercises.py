import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    Category, Exercise, ExerciseMedia, PatientProfile, ROLE_PATIENT, User,
)

PASSWORD = "correct-horse-battery"


def seed(app):
    result = app.test_cli_runner().invoke(args=["seed-exercises"])
    assert result.exit_code == 0, result.output
    return result


def login_patient(client):
    user = User(email="pat@example.com", full_name="Pat Ient", role=ROLE_PATIENT)
    user.set_password(PASSWORD)
    user.patient_profile = PatientProfile(age=30)
    db.session.add(user)
    db.session.commit()
    client.post("/login", data={"email": "pat@example.com", "password": PASSWORD})


def test_seed_creates_three_categories_and_six_exercises(app):
    seed(app)
    assert Category.query.count() == 3
    assert Exercise.query.count() == 6
    for category in Category.query.all():
        assert len(category.exercises) == 2


def test_seed_is_idempotent_and_keeps_admin_edits(app):
    seed(app)
    exercise = Exercise.query.filter_by(slug="bird-dog").one()
    exercise.description = "Edited by admin"
    db.session.commit()

    result = seed(app)
    assert "Added 0 categories and 0 exercises" in result.output
    assert Exercise.query.count() == 6
    assert Exercise.query.filter_by(slug="bird-dog").one().description == "Edited by admin"


def test_library_requires_login(client, app):
    seed(app)
    assert client.get("/exercises/").status_code == 302
    assert client.get("/exercises/bird-dog").status_code == 302


def test_library_lists_and_filters(client, app):
    seed(app)
    login_patient(client)
    resp = client.get("/exercises/")
    assert resp.status_code == 200
    assert b"Seated Knee Extension" in resp.data and b"Bird Dog" in resp.data

    resp = client.get("/exercises/?category=knee")
    assert b"Seated Knee Extension" in resp.data and b"Bird Dog" not in resp.data

    resp = client.get("/exercises/?category=nonsense")  # ignored, shows all
    assert b"Bird Dog" in resp.data


def test_detail_shows_content_and_marks_all_views_unavailable(client, app):
    seed(app)
    login_patient(client)
    resp = client.get("/exercises/glute-bridge")
    assert resp.status_code == 200
    assert b"Starting position" in resp.data
    assert b"Common mistakes" in resp.data
    assert b"Precautions" in resp.data
    assert resp.data.count(b"Not available") == 4
    for label in (b"Front view", b"Side view", b"Back view", b"45-degree view"):
        assert label in resp.data


def test_detail_shows_only_the_views_that_exist(client, app):
    seed(app)
    exercise = Exercise.query.filter_by(slug="glute-bridge").one()
    db.session.add(ExerciseMedia(
        exercise_id=exercise.id, view="side", filename="bridge-side.jpg",
        alt_text="Side view of a glute bridge", attribution="Own photo",
    ))
    db.session.commit()
    login_patient(client)

    resp = client.get("/exercises/glute-bridge")
    assert b"media/exercises/bridge-side.jpg" in resp.data
    assert resp.data.count(b"Not available") == 3  # front, back, 45-degree


def test_unknown_exercise_returns_404(client, app):
    seed(app)
    login_patient(client)
    assert client.get("/exercises/does-not-exist").status_code == 404


def test_category_in_use_cannot_be_deleted(app):
    seed(app)
    category = Category.query.filter_by(slug="knee").one()
    db.session.delete(category)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    assert Category.query.count() == 3


def test_one_image_per_view_per_exercise(app):
    seed(app)
    exercise = Exercise.query.first()
    db.session.add(ExerciseMedia(exercise_id=exercise.id, view="front", filename="a.jpg"))
    db.session.commit()
    db.session.add(ExerciseMedia(exercise_id=exercise.id, view="front", filename="b.jpg"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_invalid_view_rejected(app):
    seed(app)
    exercise = Exercise.query.first()
    with pytest.raises(ValueError):
        ExerciseMedia(exercise_id=exercise.id, view="top", filename="a.jpg")


def test_deleting_exercise_removes_its_media(app):
    seed(app)
    exercise = Exercise.query.first()
    db.session.add(ExerciseMedia(exercise_id=exercise.id, view="front", filename="a.jpg"))
    db.session.commit()
    db.session.delete(exercise)
    db.session.commit()
    assert ExerciseMedia.query.count() == 0