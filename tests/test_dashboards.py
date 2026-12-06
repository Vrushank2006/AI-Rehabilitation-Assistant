from app.extensions import db
from app.models import (
    PatientProfile, PhysioProfile, ROLE_ADMIN, ROLE_PATIENT, ROLE_PHYSIO,
    STATUS_APPROVED, User,
)

PASSWORD = "correct-horse-battery"


def make_user(email, role, name="Test User", status=STATUS_APPROVED):
    user = User(email=email, full_name=name, role=role)
    user.set_password(PASSWORD)
    if role == ROLE_PATIENT:
        user.patient_profile = PatientProfile(age=41, gender="female")
    if role == ROLE_PHYSIO:
        user.physio_profile = PhysioProfile(
            qualification="MPT Orthopaedics", approval_status=status,
            qualification_document="a" * 32 + ".pdf",
        )
    db.session.add(user)
    db.session.commit()
    return user


def login(client, email):
    return client.post("/login", data={"email": email, "password": PASSWORD})


def test_patient_dashboard_shows_profile(client, app):
    make_user("pat@example.com", ROLE_PATIENT, name="Pat Ient")
    login(client, "pat@example.com")
    resp = client.get("/patient/dashboard")
    assert resp.status_code == 200
    assert b"Pat Ient" in resp.data and b"41" in resp.data


def test_physio_dashboard_shows_profile(client, app):
    make_user("p@example.com", ROLE_PHYSIO, name="Phy Sio")
    login(client, "p@example.com")
    resp = client.get("/physio/dashboard")
    assert resp.status_code == 200
    assert b"MPT Orthopaedics" in resp.data


def test_admin_dashboard_counts(client, app):
    make_user("admin@example.com", ROLE_ADMIN)
    make_user("a@example.com", ROLE_PATIENT)
    make_user("b@example.com", ROLE_PATIENT)
    login(client, "admin@example.com")
    resp = client.get("/admin/dashboard")
    assert resp.status_code == 200
    assert b"Patients" in resp.data


def test_admin_users_list_search_and_filter(client, app):
    make_user("admin@example.com", ROLE_ADMIN)
    make_user("alice@example.com", ROLE_PATIENT, name="Alice Patient")
    make_user("bob@example.com", ROLE_PHYSIO, name="Bob Physio")
    login(client, "admin@example.com")

    resp = client.get("/admin/users")
    assert b"Alice Patient" in resp.data and b"Bob Physio" in resp.data

    resp = client.get("/admin/users?role=physio")
    assert b"Bob Physio" in resp.data and b"Alice Patient" not in resp.data

    resp = client.get("/admin/users?q=alice")
    assert b"Alice Patient" in resp.data and b"Bob Physio" not in resp.data


def test_admin_can_deactivate_and_reactivate(client, app):
    make_user("admin@example.com", ROLE_ADMIN)
    patient = make_user("a@example.com", ROLE_PATIENT)
    login(client, "admin@example.com")

    client.post(f"/admin/users/{patient.id}/toggle-active")
    assert db.session.get(User, patient.id).active is False
    resp = app.test_client().post(
        "/login", data={"email": "a@example.com", "password": PASSWORD})
    assert b"deactivated" in resp.data

    client.post(f"/admin/users/{patient.id}/toggle-active")
    assert db.session.get(User, patient.id).active is True


def test_deactivation_ends_existing_session(client, app):
    make_user("admin@example.com", ROLE_ADMIN)
    patient = make_user("a@example.com", ROLE_PATIENT)

    patient_client = app.test_client()
    login(patient_client, "a@example.com")
    assert patient_client.get("/patient/dashboard").status_code == 200

    login(client, "admin@example.com")
    client.post(f"/admin/users/{patient.id}/toggle-active")
    assert patient_client.get("/patient/dashboard").status_code == 302


def test_admin_cannot_deactivate_admin(client, app):
    admin = make_user("admin@example.com", ROLE_ADMIN)
    login(client, "admin@example.com")
    assert client.post(f"/admin/users/{admin.id}/toggle-active").status_code == 403
    assert db.session.get(User, admin.id).active is True


def test_toggle_requires_post(client, app):
    make_user("admin@example.com", ROLE_ADMIN)
    patient = make_user("a@example.com", ROLE_PATIENT)
    login(client, "admin@example.com")
    assert client.get(f"/admin/users/{patient.id}/toggle-active").status_code == 405


def test_non_admins_cannot_manage_users(client, app):
    patient = make_user("a@example.com", ROLE_PATIENT)
    make_user("b@example.com", ROLE_PATIENT)
    login(client, "a@example.com")
    assert client.get("/admin/users").status_code == 403
    assert client.post(f"/admin/users/{patient.id}/toggle-active").status_code == 403