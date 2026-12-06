import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    Connection, ConnectionRequest, PatientProfile, PhysioProfile, ROLE_PATIENT,
    ROLE_PHYSIO, STATUS_APPROVED, STATUS_PENDING, STATUS_REJECTED, User,
)

PASSWORD = "correct-horse-battery"


def make_patient(email="pat@example.com", name="Pat Ient"):
    user = User(email=email, full_name=name, role=ROLE_PATIENT)
    user.set_password(PASSWORD)
    user.patient_profile = PatientProfile(age=33, description="Sore knee after running")
    db.session.add(user)
    db.session.commit()
    return user


def make_physio(email="phy@example.com", name="Phy Sio", status=STATUS_APPROVED,
                active=True, **profile):
    user = User(email=email, full_name=name, role=ROLE_PHYSIO, active=active)
    user.set_password(PASSWORD)
    profile.setdefault("qualification", "MPT Sports")
    user.physio_profile = PhysioProfile(approval_status=status, **profile)
    db.session.add(user)
    db.session.commit()
    return user


def login(client, email):
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def request_to(client, physio):
    return client.post(f"/patient/physios/{physio.id}/request")


# ----- search and profile -----

def test_search_lists_only_approved_active_physios(client, app):
    make_physio("a@example.com", "Alice Approved")
    make_physio("b@example.com", "Bob Pending", status=STATUS_PENDING)
    make_physio("c@example.com", "Carl Rejected", status=STATUS_REJECTED)
    make_physio("d@example.com", "Dina Deactivated", active=False)
    make_patient()
    login(client, "pat@example.com")
    data = client.get("/patient/physios").data
    assert b"Alice Approved" in data
    for hidden in (b"Bob Pending", b"Carl Rejected", b"Dina Deactivated"):
        assert hidden not in data


def test_search_filters_by_text(client, app):
    make_physio("a@example.com", "Alice Approved", specialization="Knee")
    make_physio("b@example.com", "Bob Approved", specialization="Shoulder")
    make_patient()
    login(client, "pat@example.com")
    data = client.get("/patient/physios?q=shoulder").data
    assert b"Bob Approved" in data and b"Alice Approved" not in data


def test_profile_hides_private_details(client, app):
    physio = make_physio(license_number="LIC-998877", bio="Ten years in sports rehab")
    make_patient()
    login(client, "pat@example.com")
    data = client.get(f"/patient/physios/{physio.id}").data
    assert b"Ten years in sports rehab" in data
    assert b"phy@example.com" not in data
    assert b"LIC-998877" not in data


def test_profile_of_unapproved_physio_is_404(client, app):
    physio = make_physio(status=STATUS_PENDING)
    make_patient()
    login(client, "pat@example.com")
    assert client.get(f"/patient/physios/{physio.id}").status_code == 404
    assert request_to(client, physio).status_code == 404
    assert ConnectionRequest.query.count() == 0


# ----- requests -----

def test_patient_sends_request(client, app):
    physio = make_physio()
    patient = make_patient()
    login(client, "pat@example.com")
    assert request_to(client, physio).status_code == 302
    req = ConnectionRequest.query.one()
    assert req.patient_id == patient.id and req.physio_id == physio.id
    assert req.status == "pending"


def test_only_one_pending_request_at_a_time(client, app):
    first = make_physio("a@example.com", "Alice")
    second = make_physio("b@example.com", "Bob")
    make_patient()
    login(client, "pat@example.com")
    request_to(client, first)
    request_to(client, second)
    assert ConnectionRequest.query.count() == 1


def test_cancel_then_request_someone_else(client, app):
    first = make_physio("a@example.com", "Alice")
    second = make_physio("b@example.com", "Bob")
    make_patient()
    login(client, "pat@example.com")
    request_to(client, first)
    req = ConnectionRequest.query.one()
    client.post(f"/patient/requests/{req.id}/cancel")
    assert db.session.get(ConnectionRequest, req.id).status == "cancelled"
    request_to(client, second)
    assert ConnectionRequest.query.filter_by(status="pending").one().physio_id == second.id


def test_patient_cannot_cancel_another_patients_request(client, app):
    physio = make_physio()
    make_patient("one@example.com", "One")
    make_patient("two@example.com", "Two")
    login(client, "one@example.com")
    request_to(client, physio)
    req = ConnectionRequest.query.one()

    other = login(app.test_client(), "two@example.com")
    assert other.post(f"/patient/requests/{req.id}/cancel").status_code == 404
    assert db.session.get(ConnectionRequest, req.id).status == "pending"


# ----- physiotherapist responses -----

def test_physio_accepts_and_connection_is_created(client, app):
    physio = make_physio()
    patient = make_patient()
    login(client, "pat@example.com")
    request_to(client, physio)
    req = ConnectionRequest.query.one()

    physio_client = login(app.test_client(), "phy@example.com")
    assert physio_client.post(f"/physio/requests/{req.id}/accept").status_code == 302
    assert db.session.get(ConnectionRequest, req.id).status == "accepted"
    connection = Connection.query.one()
    assert connection.patient_id == patient.id and connection.physio_id == physio.id
    assert connection.source == "request"
    assert b"Pat Ient" in physio_client.get("/physio/patients").data


def test_physio_rejects_and_no_connection_is_created(client, app):
    physio = make_physio()
    make_patient()
    login(client, "pat@example.com")
    request_to(client, physio)
    req = ConnectionRequest.query.one()

    physio_client = login(app.test_client(), "phy@example.com")
    physio_client.post(f"/physio/requests/{req.id}/reject")
    assert db.session.get(ConnectionRequest, req.id).status == "rejected"
    assert Connection.query.count() == 0


def test_other_physio_cannot_answer_request(client, app):
    physio = make_physio("a@example.com", "Alice")
    make_physio("b@example.com", "Bob")
    make_patient()
    login(client, "pat@example.com")
    request_to(client, physio)
    req = ConnectionRequest.query.one()

    bob = login(app.test_client(), "b@example.com")
    assert bob.post(f"/physio/requests/{req.id}/accept").status_code == 404
    assert db.session.get(ConnectionRequest, req.id).status == "pending"
    assert Connection.query.count() == 0
    assert b"Pat Ient" not in bob.get("/physio/requests").data


def test_request_cannot_be_answered_twice(client, app):
    physio = make_physio()
    make_patient()
    login(client, "pat@example.com")
    request_to(client, physio)
    req = ConnectionRequest.query.one()

    physio_client = login(app.test_client(), "phy@example.com")
    physio_client.post(f"/physio/requests/{req.id}/accept")
    physio_client.post(f"/physio/requests/{req.id}/reject")
    assert db.session.get(ConnectionRequest, req.id).status == "accepted"


def test_connected_patient_cannot_send_another_request(client, app):
    first = make_physio("a@example.com", "Alice")
    second = make_physio("b@example.com", "Bob")
    make_patient()
    login(client, "pat@example.com")
    request_to(client, first)
    req = ConnectionRequest.query.one()
    login(app.test_client(), "a@example.com").post(f"/physio/requests/{req.id}/accept")

    request_to(client, second)
    assert ConnectionRequest.query.count() == 1
    assert Connection.query.one().physio_id == first.id


def test_physio_patient_list_shows_only_own_patients(client, app):
    mine = make_physio("a@example.com", "Alice")
    other = make_physio("b@example.com", "Bob")
    patient_a = make_patient("pa@example.com", "Mine Patient")
    patient_b = make_patient("pb@example.com", "Other Patient")
    db.session.add_all([
        Connection(patient_id=patient_a.id, physio_id=mine.id),
        Connection(patient_id=patient_b.id, physio_id=other.id),
    ])
    db.session.commit()
    login(client, "a@example.com")
    data = client.get("/physio/patients").data
    assert b"Mine Patient" in data and b"Other Patient" not in data


# ----- roles and database rules -----

def test_roles_are_enforced(client, app):
    physio = make_physio()
    make_patient()
    physio_client = login(app.test_client(), "phy@example.com")
    assert physio_client.get("/patient/physios").status_code == 403
    assert physio_client.post(f"/patient/physios/{physio.id}/request").status_code == 403

    login(client, "pat@example.com")
    assert client.get("/physio/requests").status_code == 403
    assert client.get("/physio/patients").status_code == 403


def test_database_allows_one_connection_per_patient(app):
    patient = make_patient()
    first = make_physio("a@example.com", "Alice")
    second = make_physio("b@example.com", "Bob")
    db.session.add(Connection(patient_id=patient.id, physio_id=first.id))
    db.session.commit()
    db.session.add(Connection(patient_id=patient.id, physio_id=second.id))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_database_allows_one_pending_request_per_patient(app):
    patient = make_patient()
    first = make_physio("a@example.com", "Alice")
    second = make_physio("b@example.com", "Bob")
    db.session.add(ConnectionRequest(patient_id=patient.id, physio_id=first.id))
    db.session.commit()
    db.session.add(ConnectionRequest(patient_id=patient.id, physio_id=second.id))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()