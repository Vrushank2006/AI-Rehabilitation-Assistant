from app.extensions import db
from app.models import Assessment, Connection, Feedback
from tests.test_assessment import DETECT, exercise_id, submit
from tests.test_connections import login, make_patient, make_physio
from tests.test_rules import STRAIGHT_LEG, sym


def setup(client, app, monkeypatch, connect=True):
    monkeypatch.setattr(DETECT, lambda img: sym(**STRAIGHT_LEG))
    ex_id = exercise_id(app)
    patient = make_patient()
    physio = make_physio()
    if connect:
        db.session.add(Connection(patient_id=patient.id, physio_id=physio.id))
        db.session.commit()
    login(client, "pat@example.com")
    submit(client, ex_id)
    return Assessment.query.one()


def test_physio_sees_assessment_and_patient_reads_feedback(client, app, monkeypatch):
    a = setup(client, app, monkeypatch)
    physio = login(app.test_client(), "phy@example.com")
    patient_id = a.patient_id
    assert b"Seated Knee Extension" in physio.get(f"/physio/patients/{patient_id}").data
    assert physio.get(f"/assessment/{a.id}").status_code == 200

    assert physio.post(f"/assessment/{a.id}/feedback",
                       data={"text": "Straighten the knee a little more."}).status_code == 302
    assert Feedback.query.one().physio_id is not None
    assert b"Straighten the knee" in client.get(f"/assessment/{a.id}").data
    assert b"Straighten the knee" in client.get("/patient/dashboard").data


def test_empty_feedback_rejected(client, app, monkeypatch):
    a = setup(client, app, monkeypatch)
    physio = login(app.test_client(), "phy@example.com")
    physio.post(f"/assessment/{a.id}/feedback", data={"text": "   "})
    assert Feedback.query.count() == 0


def test_unconnected_physio_cannot_view_or_give_feedback(client, app, monkeypatch):
    a = setup(client, app, monkeypatch, connect=False)
    physio = login(app.test_client(), "phy@example.com")
    assert physio.get(f"/assessment/{a.id}").status_code == 404
    assert physio.post(f"/assessment/{a.id}/feedback", data={"text": "Hi"}).status_code == 404
    assert Feedback.query.count() == 0


def test_patient_cannot_post_feedback(client, app, monkeypatch):
    a = setup(client, app, monkeypatch)
    assert client.post(f"/assessment/{a.id}/feedback", data={"text": "Self"}).status_code == 403
    assert Feedback.query.count() == 0


def test_deleting_assessment_removes_its_feedback(client, app, monkeypatch):
    a = setup(client, app, monkeypatch)
    physio = login(app.test_client(), "phy@example.com")
    physio.post(f"/assessment/{a.id}/feedback", data={"text": "Good effort"})
    client.post(f"/assessment/{a.id}/delete")
    assert Feedback.query.count() == 0