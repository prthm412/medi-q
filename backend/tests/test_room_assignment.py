import uuid
from datetime import datetime, timedelta, timezone

from app.core.security import create_access_token
from app.models.appointment import Appointment
from app.models.enums import UserRole
from app.models.user import User


def _make_user(db_session, role: UserRole):
    user = User(email=f"{role.value}-{uuid.uuid4().hex[:8]}@test.local", hashed_password="x", role=role)
    db_session.add(user)
    db_session.flush()
    token = create_access_token(subject=str(user.id), role=role.value)
    return user, {"Authorization": f"Bearer {token}"}


def _create_doctor(client, db_session):
    user, headers = _make_user(db_session, UserRole.doctor)
    response = client.post("/doctors", json={
        "user_id": str(user.id), "name": "Test Doctor", "specialization": "General Medicine",
        "working_hours_start": "09:00:00", "working_hours_end": "17:00:00", "max_daily_patients": 20,
    }, headers=headers)
    assert response.status_code == 201
    return response.json(), headers


def _create_patient(client, db_session):
    user, headers = _make_user(db_session, UserRole.patient)
    response = client.post("/patients", json={
        "user_id": str(user.id), "name": "Test Patient", "dob": "1990-01-01", "contact_info": "0000000000",
    }, headers=headers)
    assert response.status_code == 201
    return response.json(), headers


def _unique_slot() -> datetime:
    # Far in the future, so it cannot meet real dev rows.
    return datetime(2031, 1, 1, 9, 0, tzinfo=timezone.utc) + timedelta(minutes=uuid.uuid4().int % 100_000)


def _book(client, headers, doctor, patient, when, **extra):
    return client.post("/appointments", json={
        "patient_id": patient["id"],
        "doctor_id": doctor["id"],
        "scheduled_time": when.isoformat(),
        "urgency_level": 3,
        **extra,
    }, headers=headers)


def test_booking_without_room_gives_each_doctor_a_free_room(client, db_session):
    doctor_a, _ = _create_doctor(client, db_session)
    doctor_b, _ = _create_doctor(client, db_session)
    patient_a, headers_a = _create_patient(client, db_session)
    patient_b, headers_b = _create_patient(client, db_session)
    when = _unique_slot()

    first = _book(client, headers_a, doctor_a, patient_a, when)
    second = _book(client, headers_b, doctor_b, patient_b, when)

    assert first.status_code == 201
    assert second.status_code == 201
    room_a = db_session.get(Appointment, uuid.UUID(first.json()["id"])).room_id
    room_b = db_session.get(Appointment, uuid.UUID(second.json()["id"])).room_id
    assert room_a != room_b


def test_explicit_room_still_conflicts(client, db_session):
    doctor_a, _ = _create_doctor(client, db_session)
    doctor_b, _ = _create_doctor(client, db_session)
    patient_a, headers_a = _create_patient(client, db_session)
    patient_b, headers_b = _create_patient(client, db_session)
    when = _unique_slot()
    room = uuid.uuid4().int % 1_000_000 + 1000

    assert _book(client, headers_a, doctor_a, patient_a, when, room_id=room).status_code == 201
    assert _book(client, headers_b, doctor_b, patient_b, when, room_id=room).status_code == 409


def test_same_doctor_same_time_is_refused_without_a_room(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient_a, headers_a = _create_patient(client, db_session)
    patient_b, headers_b = _create_patient(client, db_session)
    when = _unique_slot()

    assert _book(client, headers_a, doctor, patient_a, when).status_code == 201
    assert _book(client, headers_b, doctor, patient_b, when).status_code == 409