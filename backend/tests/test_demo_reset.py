import uuid

import pytest

from app.core.config import settings
from app.core.redis_client import redis_client
from app.core.security import create_access_token
from app.db.seed import apply_seed
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.enums import AppointmentStatus, UserRole
from app.models.user import User
from app.models.medical_record import MedicalRecord


@pytest.fixture
def demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)


@pytest.fixture
def seeded(db_session):
    apply_seed(db_session)


def _headers(db_session, email: str, role: UserRole):
    user = db_session.query(User).filter(User.email == email).one()
    token = create_access_token(subject=str(user.id), role=role.value)
    return {"Authorization": f"Bearer {token}"}


def _admin(db_session):
    return _headers(db_session, "admin@mediq.dev", UserRole.admin)


def test_status_reports_the_flag(client, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.get("/demo/status").json() == {"enabled": False}
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    assert client.get("/demo/status").json() == {"enabled": True}


def test_reset_does_not_exist_when_demo_mode_is_off(client, db_session, seeded, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    response = client.post("/demo/reset", headers=_admin(db_session))
    assert response.status_code == 404


@pytest.mark.parametrize("email,role", [
    ("patient1@mediq.dev", UserRole.patient),
    ("dr.sharma@mediq.dev", UserRole.doctor),
])
def test_only_admin_can_reset(client, db_session, seeded, demo_mode, email, role):
    response = client.post("/demo/reset", headers=_headers(db_session, email, role))
    assert response.status_code == 403


def test_reset_requires_login(client, demo_mode):
    assert client.post("/demo/reset").status_code in (401, 403)


def test_reset_after_check_in_leaves_patient_not_checked_in(client, db_session, seeded, demo_mode):
    admin = _admin(db_session)
    assert client.post("/demo/reset", headers=admin).status_code == 200

    patient = _headers(db_session, "patient2@mediq.dev", UserRole.patient)
    visit = client.get("/queue/today", headers=patient).json()
    assert visit["checked_in"] is False

    checkin = client.post("/queue/checkin", json={"appointment_id": visit["appointment_id"]}, headers=patient)
    assert checkin.status_code == 201
    assert client.get("/queue/today", headers=patient).json()["checked_in"] is True
    assert redis_client.zcard(f"queue:{visit['doctor_id']}") == 1

    assert client.post("/demo/reset", headers=admin).status_code == 200

    after = client.get("/queue/today", headers=patient).json()
    assert after["checked_in"] is False
    assert after["position"] is None
    assert redis_client.zcard(f"queue:{visit['doctor_id']}") == 0
    assert client.get(f"/queue/position/{visit['appointment_id']}", headers=patient).status_code == 404


def test_reset_leaves_three_scheduled_appointments_for_today(client, db_session, seeded, demo_mode):
    assert client.post("/demo/reset", headers=_admin(db_session)).status_code == 200

    scheduled = db_session.query(Appointment).filter(Appointment.status == AppointmentStatus.scheduled).all()
    assert len(scheduled) == 3
    assert all(a.checked_in_at is None for a in scheduled)


def test_reset_removes_accounts_created_through_signup(client, db_session, seeded, demo_mode):
    email = f"visitor-{uuid.uuid4().hex[:8]}@example.com"
    credentials = {"email": email, "password": "testpass123"}
    assert client.post("/auth/signup", json=credentials).status_code == 201
    assert client.post("/auth/login", json=credentials).status_code == 200

    assert client.post("/demo/reset", headers=_admin(db_session)).status_code == 200

    assert client.post("/auth/login", json=credentials).status_code == 401


def test_reset_restores_seed_profiles_with_the_same_id(client, db_session, seeded, demo_mode):
    doctor = (
        db_session.query(Doctor).join(User, Doctor.user_id == User.id)
        .filter(User.email == "dr.sharma@mediq.dev").one()
    )
    doctor_id = doctor.id
    doctor.name = "Someone Else"
    db_session.flush()

    assert client.post("/demo/reset", headers=_admin(db_session)).status_code == 200

    db_session.refresh(doctor)
    assert doctor.id == doctor_id
    assert doctor.name == "Dr. Anjali Sharma"


def test_reset_seeds_history_for_the_analytics(client, db_session, seeded, demo_mode):
    admin = _admin(db_session)
    assert client.post("/demo/reset", headers=admin).status_code == 200

    summary = client.get("/analytics/summary?days=14", headers=admin).json()
    assert any(day["booked"] > 0 for day in summary["days"])
    assert summary["avg_wait_minutes"] is not None
    assert 0 < summary["no_show_rate_pct"] < 40


def test_every_completed_demo_visit_has_a_record_for_its_prescription(client, db_session, seeded, demo_mode):
    assert client.post("/demo/reset", headers=_admin(db_session)).status_code == 200

    completed = db_session.query(Appointment).filter(Appointment.status == AppointmentStatus.completed).count()
    assert completed > 0
    assert db_session.query(MedicalRecord).count() == completed


def test_ensure_fresh_does_nothing_when_today_already_has_visits(client, db_session, seeded, demo_mode):
    assert client.post("/demo/reset", headers=_admin(db_session)).status_code == 200

    patient = _headers(db_session, "patient2@mediq.dev", UserRole.patient)
    visit = client.get("/queue/today", headers=patient).json()
    checkin = client.post("/queue/checkin", json={"appointment_id": visit["appointment_id"]}, headers=patient)
    assert checkin.status_code == 201

    response = client.post("/demo/ensure-fresh")

    assert response.status_code == 200
    assert response.json() == {"reset": False}
    assert client.get("/queue/today", headers=patient).json()["checked_in"] is True


def test_ensure_fresh_resets_when_today_has_no_visits(client, db_session, seeded, demo_mode):
    assert client.post("/demo/reset", headers=_admin(db_session)).status_code == 200
    # The morning after: the history is still there, but today's visits are gone.
    db_session.query(Appointment).filter(
        Appointment.status == AppointmentStatus.scheduled
    ).delete(synchronize_session=False)
    db_session.flush()

    response = client.post("/demo/ensure-fresh")

    assert response.status_code == 200
    assert response.json() == {"reset": True}
    scheduled = db_session.query(Appointment).filter(Appointment.status == AppointmentStatus.scheduled).all()
    assert len(scheduled) == 3


def test_ensure_fresh_does_not_exist_when_demo_mode_is_off(client, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.post("/demo/ensure-fresh").status_code == 404