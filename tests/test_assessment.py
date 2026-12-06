import io

import cv2
import numpy as np

from app.extensions import db
from app.models import Assessment, Connection
from tests.test_connections import login, make_patient, make_physio
from tests.test_rules import STRAIGHT_LEG, sym

DETECT = "app.services.pose.report.detect_landmarks"


def png(uniform=False):
    if uniform:
        img = np.full((480, 480, 3), 128, dtype=np.uint8)
    else:
        img = np.random.default_rng(1).integers(0, 255, (480, 480, 3), dtype=np.uint8)
    return cv2.imencode(".png", img)[1].tobytes()


def exercise_id(app):
    app.test_cli_runner().invoke(args=["seed-exercises"])
    from app.models import Exercise
    return Exercise.query.filter_by(slug="seated-knee-extension").one().id


def submit(client, ex_id, data=None, view="side", name="a.png"):
    return client.post("/assessment/new", content_type="multipart/form-data", data={
        "exercise_id": ex_id, "image_0": (io.BytesIO(data or png()), name), "view_0": view})


def test_successful_assessment_is_stored(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    resp = submit(client, ex_id)
    assert resp.status_code == 302
    a = Assessment.query.one()
    assert a.score == 100 and a.status == "complete" and len(a.images) == 1
    assert (app.config["ASSESSMENT_UPLOAD_DIR"] / a.images[0].stored_filename).is_file()
    page = client.get(f"/assessment/{a.id}")
    assert page.status_code == 200 and b"100/100" in page.data
    assert b"Seated Knee Extension" in client.get("/assessment/history").data


def test_wrong_view_gives_no_score_and_saves_nothing(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    resp = submit(client, ex_id, view="front")
    assert resp.status_code == 200 and b"Side view" in resp.data
    assert Assessment.query.count() == 0
    assert list(app.config["ASSESSMENT_UPLOAD_DIR"].glob("*")) == []


def test_no_pose_detected_saves_nothing(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: None)
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    resp = submit(client, ex_id)
    assert b"No body was detected" in resp.data
    assert Assessment.query.count() == 0


def test_blurry_image_is_rejected_with_explanation(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    resp = submit(client, ex_id, data=png(uniform=True))
    assert b"blurry" in resp.data
    assert Assessment.query.count() == 0


def test_fake_image_rejected(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    resp = submit(client, ex_id, data=b"<script>alert(1)</script>")
    assert b"does not match" in resp.data
    assert Assessment.query.count() == 0


def test_report_access_control(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    owner = make_patient()
    login(client, "pat@example.com")
    submit(client, ex_id)
    a = Assessment.query.one()
    image_url = f"/assessment/{a.id}/image/{a.images[0].id}"
    assert client.get(image_url).status_code == 200

    make_patient("other@example.com", "Other")
    other = login(app.test_client(), "other@example.com")
    assert other.get(f"/assessment/{a.id}").status_code == 404
    assert other.get(image_url).status_code == 404

    physio = make_physio()
    stranger = login(app.test_client(), "phy@example.com")
    assert stranger.get(f"/assessment/{a.id}").status_code == 404
    db.session.add(Connection(patient_id=owner.id, physio_id=physio.id))
    db.session.commit()
    assert stranger.get(f"/assessment/{a.id}").status_code == 200
    assert stranger.get(image_url).status_code == 200


def test_assessment_requires_patient_role(client, app):
    assert client.get("/assessment/new").status_code == 302
    make_physio()
    login(client, "phy@example.com")
    assert client.get("/assessment/new").status_code == 403
def test_patient_can_delete_own_assessment_and_files(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    submit(client, ex_id)
    a = Assessment.query.one()
    stored = app.config["ASSESSMENT_UPLOAD_DIR"] / a.images[0].stored_filename
    assert stored.is_file()

    assert client.post(f"/assessment/{a.id}/delete").status_code == 302
    assert Assessment.query.count() == 0
    assert not stored.exists()


def test_cannot_delete_someone_elses_assessment(client, app, monkeypatch):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    make_patient()
    login(client, "pat@example.com")
    submit(client, ex_id)
    a = Assessment.query.one()

    make_patient("other@example.com", "Other")
    other = login(app.test_client(), "other@example.com")
    assert other.post(f"/assessment/{a.id}/delete").status_code == 404
    assert Assessment.query.count() == 1

    make_physio()
    physio = login(app.test_client(), "phy@example.com")
    assert physio.post(f"/assessment/{a.id}/delete").status_code == 403
    assert Assessment.query.count() == 1