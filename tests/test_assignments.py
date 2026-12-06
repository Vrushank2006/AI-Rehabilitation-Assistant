from app.extensions import db
from app.models import Connection, CompletionLog, ExerciseAssignment
from tests.test_connections import login, make_patient, make_physio


def setup(app):
    app.test_cli_runner().invoke(args=["seed-exercises"])
    physio = make_physio()
    patient = make_patient()
    db.session.add(Connection(patient_id=patient.id, physio_id=physio.id))
    db.session.commit()
    return physio, patient


def test_assign_and_complete(client, app):
    physio, patient = setup(app)
    login(client, "phy@example.com")
    r = client.post(f"/physio/patients/{patient.id}", data={
        "exercise_id": 1, "repetitions": 10, "frequency": "Twice daily"})
    assert r.status_code == 302
    a = ExerciseAssignment.query.one()
    pc = login(app.test_client(), "pat@example.com")
    assert b"Twice daily" in pc.get("/patient/exercises").data
    pc.post(f"/patient/assignments/{a.id}/complete")
    assert CompletionLog.query.count() == 1


def test_unconnected_physio_cannot_assign(client, app):
    physio, patient = setup(app)
    make_physio("o@example.com", "Other")
    login(client, "o@example.com")
    assert client.get(f"/physio/patients/{patient.id}").status_code == 404
    assert client.post(f"/physio/patients/{patient.id}", data={
        "exercise_id": 1, "repetitions": 10, "frequency": "Once daily"}).status_code == 404
    assert ExerciseAssignment.query.count() == 0


def test_patient_cannot_complete_others_assignment(client, app):
    physio, patient = setup(app)
    db.session.add(ExerciseAssignment(patient_id=patient.id, physio_id=physio.id,
                                      exercise_id=1, repetitions=5, frequency="Once daily"))
    db.session.commit()
    make_patient("x@example.com", "X")
    login(client, "x@example.com")
    assert client.post("/patient/assignments/1/complete").status_code == 404
    assert CompletionLog.query.count() == 0