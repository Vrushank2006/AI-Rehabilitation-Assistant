import io

from app.extensions import db
from app.models import (
    PatientProfile, PhysioProfile, ROLE_ADMIN, ROLE_PATIENT, ROLE_PHYSIO,
    STATUS_APPROVED, STATUS_PENDING, STATUS_REJECTED, User,
)

PASSWORD = "correct-horse-battery"


def make_user(email, role, status=None):
    user = User(email=email, full_name="Test User", role=role)
    user.set_password(PASSWORD)
    if role == ROLE_PATIENT:
        user.patient_profile = PatientProfile(age=30)
    if role == ROLE_PHYSIO:
        user.physio_profile = PhysioProfile(
            qualification="BPT", approval_status=status or STATUS_PENDING,
            qualification_document="a" * 32 + ".pdf",
        )
    db.session.add(user)
    db.session.commit()
    return user


def login(client, email, password=PASSWORD, **kwargs):
    return client.post("/login", data={"email": email, "password": password}, **kwargs)


PATIENT_FORM = {
    "full_name": "Pat Ient", "email": "pat@example.com",
    "password": PASSWORD, "confirm_password": PASSWORD, "age": "34",
}


def test_register_patient_creates_profile_and_logs_in(client, app):
    resp = client.post("/register/patient", data=PATIENT_FORM)
    assert resp.status_code == 302
    user = User.query.filter_by(email="pat@example.com").one()
    assert user.role == ROLE_PATIENT
    assert user.patient_profile.age == 34
    assert client.get("/patient/dashboard").status_code == 200


def test_register_rejects_duplicate_email(client, app):
    make_user("pat@example.com", ROLE_PATIENT)
    resp = client.post("/register/patient", data=PATIENT_FORM)
    assert resp.status_code == 200
    assert b"already exists" in resp.data
    assert User.query.count() == 1


def test_register_rejects_short_password_and_bad_age(client, app):
    data = dict(PATIENT_FORM, password="short", confirm_password="short", age="0")
    resp = client.post("/register/patient", data=data)
    assert resp.status_code == 200
    assert User.query.count() == 0


def test_login_wrong_password(client, app):
    make_user("a@example.com", ROLE_PATIENT)
    resp = login(client, "a@example.com", "wrong-password-123")
    assert b"Invalid email or password" in resp.data
    assert client.get("/patient/dashboard").status_code == 302


def test_login_and_logout(client, app):
    make_user("a@example.com", ROLE_PATIENT)
    assert login(client, "a@example.com").status_code == 302
    assert client.get("/patient/dashboard").status_code == 200
    assert client.get("/logout").status_code == 405  # POST only
    client.post("/logout")
    assert client.get("/patient/dashboard").status_code == 302


def test_pending_physio_cannot_login(client, app):
    make_user("p@example.com", ROLE_PHYSIO, STATUS_PENDING)
    resp = login(client, "p@example.com")
    assert resp.status_code == 200
    assert b"awaiting administrator approval" in resp.data
    assert client.get("/physio/dashboard").status_code == 302


def test_rejected_physio_cannot_login(client, app):
    make_user("p@example.com", ROLE_PHYSIO, STATUS_REJECTED)
    resp = login(client, "p@example.com")
    assert b"not approved" in resp.data


def test_approved_physio_can_login(client, app):
    make_user("p@example.com", ROLE_PHYSIO, STATUS_APPROVED)
    assert login(client, "p@example.com").status_code == 302
    assert client.get("/physio/dashboard").status_code == 200


def test_deactivated_user_cannot_login(client, app):
    user = make_user("a@example.com", ROLE_PATIENT)
    user.active = False
    db.session.commit()
    resp = login(client, "a@example.com")
    assert b"deactivated" in resp.data


def test_dashboard_requires_login(client, app):
    resp = client.get("/admin/dashboard")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_patient_cannot_access_admin_or_physio_areas(client, app):
    make_user("a@example.com", ROLE_PATIENT)
    login(client, "a@example.com")
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/admin/physios").status_code == 403
    assert client.get("/physio/dashboard").status_code == 403


def test_login_ignores_external_next_url(client, app):
    make_user("a@example.com", ROLE_PATIENT)
    resp = login(client, "a@example.com", query_string={"next": "https://evil.example/"})
    assert resp.status_code == 302
    assert "evil.example" not in resp.headers["Location"]
    resp = login_again = None  # fresh client for the protocol-relative case
    other = app.test_client()
    resp = other.post("/login?next=//evil.example", data={"email": "a@example.com", "password": PASSWORD})
    assert "evil.example" not in resp.headers["Location"]


def test_physio_registration_requires_document(client, app):
    data = {
        "full_name": "Phy Sio", "email": "p@example.com",
        "password": PASSWORD, "confirm_password": PASSWORD, "qualification": "BPT",
    }
    resp = client.post("/register/physio", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    assert User.query.count() == 0


def test_physio_registration_stores_pending_profile_and_file(client, app):
    data = {
        "full_name": "Phy Sio", "email": "p@example.com",
        "password": PASSWORD, "confirm_password": PASSWORD, "qualification": "BPT",
        "document": (io.BytesIO(b"%PDF-1.4 test document"), "my cert.pdf"),
    }
    resp = client.post("/register/physio", data=data, content_type="multipart/form-data")
    assert resp.status_code == 302
    profile = User.query.filter_by(email="p@example.com").one().physio_profile
    assert profile.approval_status == STATUS_PENDING
    stored = app.config["QUALIFICATION_UPLOAD_DIR"] / profile.qualification_document
    assert stored.is_file()
    assert "cert" not in profile.qualification_document  # user filename not reused


def test_physio_registration_rejects_fake_pdf(client, app):
    data = {
        "full_name": "Phy Sio", "email": "p@example.com",
        "password": PASSWORD, "confirm_password": PASSWORD, "qualification": "BPT",
        "document": (io.BytesIO(b"<script>alert(1)</script>"), "cert.pdf"),
    }
    resp = client.post("/register/physio", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    assert User.query.count() == 0


def test_admin_can_approve_and_reject(client, app):
    admin = make_user("admin@example.com", ROLE_ADMIN)
    physio = make_user("p@example.com", ROLE_PHYSIO, STATUS_PENDING)
    login(client, "admin@example.com")
    pid = physio.physio_profile.id

    client.post(f"/admin/physios/{pid}/approve")
    assert db.session.get(PhysioProfile, pid).approval_status == STATUS_APPROVED
    assert db.session.get(PhysioProfile, pid).reviewed_by_id == admin.id

    client.post(f"/admin/physios/{pid}/reject", data={"reason": "Unclear document"})
    profile = db.session.get(PhysioProfile, pid)
    assert profile.approval_status == STATUS_REJECTED
    assert profile.rejection_reason == "Unclear document"


def test_patient_cannot_approve_physio(client, app):
    make_user("a@example.com", ROLE_PATIENT)
    physio = make_user("p@example.com", ROLE_PHYSIO, STATUS_PENDING)
    login(client, "a@example.com")
    resp = client.post(f"/admin/physios/{physio.physio_profile.id}/approve")
    assert resp.status_code == 403
    assert physio.physio_profile.approval_status == STATUS_PENDING


def test_qualification_document_access_control(client, app):
    physio = make_user("p@example.com", ROLE_PHYSIO, STATUS_APPROVED)
    make_user("admin@example.com", ROLE_ADMIN)
    make_user("other@example.com", ROLE_PATIENT)

    directory = app.config["QUALIFICATION_UPLOAD_DIR"]
    directory.mkdir(parents=True, exist_ok=True)
    (directory / physio.physio_profile.qualification_document).write_bytes(b"%PDF-1.4 x")
    url = f"/files/qualification/{physio.physio_profile.id}"

    assert client.get(url).status_code == 302  # not logged in

    login(client, "other@example.com")
    assert client.get(url).status_code == 403  # unrelated patient
    client.post("/logout")

    login(client, "admin@example.com")
    assert client.get(url).status_code == 200  # admin
    client.post("/logout")

    login(client, "p@example.com")
    assert client.get(url).status_code == 200  # owner