import io

from app.extensions import db
from app.models import (
    Category, Exercise, ExerciseMedia, PatientProfile, ROLE_ADMIN, ROLE_PATIENT, User,
)

PASSWORD = "correct-horse-battery"
JPEG = b"\xff\xd8\xff\xe0 fake jpeg body"


def seed(app):
    assert app.test_cli_runner().invoke(args=["seed-exercises"]).exit_code == 0


def login_as(client, role, email="u@example.com"):
    user = User(email=email, full_name="Test User", role=role)
    user.set_password(PASSWORD)
    if role == ROLE_PATIENT:
        user.patient_profile = PatientProfile(age=30)
    db.session.add(user)
    db.session.commit()
    client.post("/login", data={"email": email, "password": PASSWORD})


def image(content=JPEG, name="photo.jpg"):
    return (io.BytesIO(content), name)


def upload(client, exercise, view, **extra):
    data = {"image": image(), "alt_text": "Alt", "attribution": "Own photo"}
    data.update(extra)
    return client.post(
        f"/admin/exercises/{exercise.id}/media/{view}",
        data=data, content_type="multipart/form-data",
    )


def exercise_data(category_id, **extra):
    data = {
        "category_id": category_id, "name": "Heel Slide",
        "description": "Gentle knee bending.", "starting_position": "Lie on your back.",
        "instructions": "Slide the heel\nReturn slowly", "correct_posture": "Back flat",
        "common_mistakes": "Moving too fast", "precautions": "Stop if painful",
        "rule_key": "knee_heel_slide",
    }
    data.update(extra)
    return data


# ----- access control -----

def test_patient_cannot_use_admin_content_pages(client, app):
    seed(app)
    login_as(client, ROLE_PATIENT)
    exercise = Exercise.query.first()
    category = Category.query.first()
    for url in ("/admin/categories", "/admin/exercises", "/admin/exercises/new",
                f"/admin/exercises/{exercise.id}/media"):
        assert client.get(url).status_code == 403
    assert client.post(f"/admin/categories/{category.id}/delete").status_code == 403
    assert client.post(f"/admin/exercises/{exercise.id}/delete").status_code == 403
    assert upload(client, exercise, "front").status_code == 403
    assert ExerciseMedia.query.count() == 0


# ----- categories -----

def test_admin_creates_edits_category(client, app):
    login_as(client, ROLE_ADMIN)
    client.post("/admin/categories/new", data={"name": "Hip Rehabilitation"})
    category = Category.query.filter_by(name="Hip Rehabilitation").one()
    assert category.slug == "hip-rehabilitation"

    client.post(f"/admin/categories/{category.id}/edit",
                data={"name": "Hip and Pelvis", "description": "New text"})
    category = db.session.get(Category, category.id)
    assert category.name == "Hip and Pelvis"
    assert category.slug == "hip-rehabilitation"  # slug is stable


def test_duplicate_category_name_rejected(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    resp = client.post("/admin/categories/new", data={"name": "knee rehabilitation"})
    assert resp.status_code == 200
    assert b"already exists" in resp.data
    assert Category.query.count() == 3


def test_category_with_exercises_cannot_be_deleted_but_empty_one_can(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    knee = Category.query.filter_by(slug="knee").one()
    client.post(f"/admin/categories/{knee.id}/delete")
    assert Category.query.count() == 3

    client.post("/admin/categories/new", data={"name": "Empty"})
    empty = Category.query.filter_by(name="Empty").one()
    client.post(f"/admin/categories/{empty.id}/delete")
    assert Category.query.count() == 3


# ----- exercises -----

def test_admin_creates_exercise_visible_in_library(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    knee = Category.query.filter_by(slug="knee").one()
    resp = client.post("/admin/exercises/new", data=exercise_data(knee.id))
    assert resp.status_code == 302
    exercise = Exercise.query.filter_by(slug="heel-slide").one()
    assert exercise.instruction_steps == ["Slide the heel", "Return slowly"]
    assert b"Heel Slide" in client.get("/exercises/").data


def test_exercise_validation_and_duplicate_name(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    knee = Category.query.filter_by(slug="knee").one()
    resp = client.post("/admin/exercises/new",
                       data=exercise_data(knee.id, name="Partial Squat"))
    assert b"already exists" in resp.data
    resp = client.post("/admin/exercises/new",
                       data=exercise_data(knee.id, rule_key="Bad Key!"))
    assert resp.status_code == 200
    assert Exercise.query.count() == 6


def test_admin_edits_exercise_keeping_slug(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.filter_by(slug="bird-dog").one()
    resp = client.post(
        f"/admin/exercises/{exercise.id}/edit",
        data=exercise_data(exercise.category_id, name="Bird Dog Advanced"))
    assert resp.status_code == 302
    exercise = db.session.get(Exercise, exercise.id)
    assert exercise.name == "Bird Dog Advanced"
    assert exercise.slug == "bird-dog"


def test_delete_exercise_removes_media_files(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.filter_by(slug="bird-dog").one()
    upload(client, exercise, "front")
    stored = app.config["EXERCISE_MEDIA_DIR"] / ExerciseMedia.query.one().filename
    assert stored.is_file()

    client.post(f"/admin/exercises/{exercise.id}/delete")
    assert Exercise.query.count() == 5
    assert ExerciseMedia.query.count() == 0
    assert not stored.exists()


# ----- demonstration images -----

def test_upload_image_stores_file_and_row(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.filter_by(slug="glute-bridge").one()
    resp = upload(client, exercise, "side", attribution="Own photo, 2026")
    assert resp.status_code == 302
    media = ExerciseMedia.query.one()
    assert media.view == "side" and media.attribution == "Own photo, 2026"
    assert "photo" not in media.filename  # original name not reused
    assert (app.config["EXERCISE_MEDIA_DIR"] / media.filename).is_file()

    page = client.get("/exercises/glute-bridge")
    assert page.data.count(b"Not available") == 3


def test_upload_requires_attribution(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.first()
    upload(client, exercise, "front", attribution="")
    assert ExerciseMedia.query.count() == 0


def test_upload_rejects_fake_image_and_wrong_type(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.first()
    upload(client, exercise, "front", image=image(b"<script>alert(1)</script>", "x.jpg"))
    upload(client, exercise, "front", image=image(b"%PDF-1.4", "x.pdf"))
    assert ExerciseMedia.query.count() == 0
    assert list(app.config["EXERCISE_MEDIA_DIR"].glob("*")) == []


def test_invalid_view_returns_404(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    assert upload(client, Exercise.query.first(), "top").status_code == 404


def test_replace_image_deletes_old_file(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.first()
    upload(client, exercise, "front")
    old = ExerciseMedia.query.one().filename
    upload(client, exercise, "front", image=image(b"\x89PNG\r\n\x1a\n data", "new.png"))
    media = ExerciseMedia.query.one()
    assert media.filename != old and media.filename.endswith(".png")
    assert not (app.config["EXERCISE_MEDIA_DIR"] / old).exists()
    assert (app.config["EXERCISE_MEDIA_DIR"] / media.filename).is_file()


def test_update_details_without_new_file_keeps_image(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.first()
    upload(client, exercise, "front")
    filename = ExerciseMedia.query.one().filename
    client.post(f"/admin/exercises/{exercise.id}/media/front",
                data={"alt_text": "New alt", "attribution": "Licensed CC-BY"},
                content_type="multipart/form-data")
    media = ExerciseMedia.query.one()
    assert media.filename == filename
    assert media.alt_text == "New alt" and media.attribution == "Licensed CC-BY"


def test_remove_image_marks_view_unavailable(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    exercise = Exercise.query.filter_by(slug="bird-dog").one()
    upload(client, exercise, "back")
    stored = app.config["EXERCISE_MEDIA_DIR"] / ExerciseMedia.query.one().filename
    client.post(f"/admin/exercises/{exercise.id}/media/back/delete")
    assert ExerciseMedia.query.count() == 0
    assert not stored.exists()
    assert client.get("/exercises/bird-dog").data.count(b"Not available") == 4
    def test_admin_list_pages_render_content(client, app):
    seed(app)
    login_as(client, ROLE_ADMIN)
    for url, expected in (
        ("/admin/exercises", b"Add exercise"),
        ("/admin/categories", b"Add category"),
    ):
        resp = client.get(url)
        assert resp.status_code == 200
        assert expected in resp.data