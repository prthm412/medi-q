import uuid
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.security import create_access_token
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus, UserRole
from app.models.user import User

CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)


def _make_user(db_session, suffix: str, role: UserRole):
    user = User(email=f"{role.value}-{suffix}@test.local", hashed_password="x", role=role)
    db_session.add(user)
    db_session.flush()
    token = create_access_token(subject=str(user.id), role=role.value)
    return user, {"Authorization": f"Bearer {token}"}


def _create_doctor(client, db_session):
    suffix = uuid.uuid4().hex[:8]
    user, headers = _make_user(db_session, suffix, UserRole.doctor)
    response = client.post("/doctors", json={
        "user_id": str(user.id),
        "name": "Test Doctor",
        "specialization": "General Medicine",
        "working_hours_start": "09:00:00",
        "working_hours_end": "17:00:00",
        "max_daily_patients": 20,
    }, headers=headers)
    assert response.status_code == 201
    return response.json(), headers


def _create_patient(client, db_session):
    suffix = uuid.uuid4().hex[:8]
    user, headers = _make_user(db_session, suffix, UserRole.patient)
    response = client.post("/patients", json={
        "user_id": str(user.id),
        "name": "Test Patient",
        "dob": "1990-01-01",
        "contact_info": "0000000000",
    }, headers=headers)
    assert response.status_code == 201
    return response.json(), headers


def _today_noon_utc():
    # Noon on the clinic's current date, so the same-day check-in rule always holds.
    today = datetime.now(CLINIC_TZ).date()
    return datetime.combine(today, time(12, 0), tzinfo=CLINIC_TZ).astimezone(timezone.utc)


def _add_appointment(db_session, patient_id, doctor_id):
    appointment = Appointment(
        patient_id=patient_id,
        doctor_id=doctor_id,
        room_id=1000 + uuid.uuid4().int % 100000,
        scheduled_time=_today_noon_utc(),
        status=AppointmentStatus.scheduled,
        urgency_level=2,
    )
    db_session.add(appointment)
    db_session.flush()
    return appointment


def test_patients_me_returns_own_profile(client, db_session):
    patient, headers = _create_patient(client, db_session)
    response = client.get("/patients/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == patient["id"]


def test_patients_me_404_without_profile(client, db_session):
    _, headers = _make_user(db_session, uuid.uuid4().hex[:8], UserRole.patient)
    assert client.get("/patients/me", headers=headers).status_code == 404


def test_doctors_me_returns_own_profile(client, db_session):
    doctor, headers = _create_doctor(client, db_session)
    response = client.get("/doctors/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == doctor["id"]


def test_patient_cannot_use_doctor_endpoints(client, db_session):
    _, headers = _create_patient(client, db_session)
    assert client.get("/doctors/me", headers=headers).status_code == 403
    assert client.get("/doctors/me/appointments", headers=headers).status_code == 403


def test_doctor_appointments_scoped_to_own(client, db_session):
    doctor_a, headers_a = _create_doctor(client, db_session)
    _, headers_b = _create_doctor(client, db_session)
    patient, _ = _create_patient(client, db_session)
    _add_appointment(db_session, uuid.UUID(patient["id"]), uuid.UUID(doctor_a["id"]))

    own = client.get("/doctors/me/appointments", headers=headers_a)
    other = client.get("/doctors/me/appointments", headers=headers_b)
    assert own.status_code == 200 and len(own.json()) == 1
    assert other.status_code == 200 and other.json() == []


def test_medical_records_owner_ok_other_patient_denied(client, db_session):
    patient_a, headers_a = _create_patient(client, db_session)
    _, headers_b = _create_patient(client, db_session)

    own = client.get("/medical-records", params={"patient_id": patient_a["id"]}, headers=headers_a)
    assert own.status_code == 200
    assert own.json() == []

    other = client.get("/medical-records", params={"patient_id": patient_a["id"]}, headers=headers_b)
    assert other.status_code == 403


def test_analytics_admin_ok_patient_denied(client, db_session):
    _, admin_headers = _make_user(db_session, uuid.uuid4().hex[:8], UserRole.admin)
    _, patient_headers = _create_patient(client, db_session)

    ok = client.get("/analytics/summary", params={"days": 7}, headers=admin_headers)
    assert ok.status_code == 200
    body = ok.json()
    assert len(body["days"]) == 7
    assert "no_show_rate_pct" in body
    assert "avg_wait_minutes" in body

    assert client.get("/analytics/summary", headers=patient_headers).status_code == 403


def test_analytics_rejects_out_of_range_days(client, db_session):
    _, admin_headers = _make_user(db_session, uuid.uuid4().hex[:8], UserRole.admin)
    assert client.get("/analytics/summary", params={"days": 0}, headers=admin_headers).status_code == 422
    assert client.get("/analytics/summary", params={"days": 91}, headers=admin_headers).status_code == 422


def test_queue_position_404_then_200_after_checkin(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, headers = _create_patient(client, db_session)
    appointment = _add_appointment(db_session, uuid.UUID(patient["id"]), uuid.UUID(doctor["id"]))

    assert client.get(f"/queue/position/{appointment.id}", headers=headers).status_code == 404

    checkin = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=headers)
    assert checkin.status_code == 201

    position = client.get(f"/queue/position/{appointment.id}", headers=headers)
    assert position.status_code == 200
    assert position.json()["position"] == 1

    db_session.refresh(appointment)
    assert appointment.checked_in_at is not None


def test_starting_appointment_records_started_at(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    patient, _ = _create_patient(client, db_session)
    appointment = _add_appointment(db_session, uuid.UUID(patient["id"]), uuid.UUID(doctor["id"]))
    assert appointment.started_at is None

    response = client.patch(
        f"/appointments/{appointment.id}/status",
        json={"status": "in_progress"},
        headers=doctor_headers,
    )
    assert response.status_code == 200

    db_session.refresh(appointment)
    assert appointment.started_at is not None