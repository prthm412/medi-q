import uuid
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.security import create_access_token
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.enums import AppointmentStatus, UserRole
from app.models.user import User

CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)
DAY = date(2027, 1, 11)


def _make_user(db_session, role: UserRole):
    user = User(
        email=f"{role.value}-{uuid.uuid4().hex[:8]}@test.local",
        hashed_password="x",
        role=role,
    )
    db_session.add(user)
    db_session.flush()
    token = create_access_token(subject=str(user.id), role=role.value)
    return user, {"Authorization": f"Bearer {token}"}


def _create_doctor(client, db_session, specialization="General Medicine"):
    user, headers = _make_user(db_session, UserRole.doctor)
    response = client.post("/doctors", json={
        "user_id": str(user.id),
        "name": "Test Doctor",
        "specialization": specialization,
        "working_hours_start": "09:00:00",
        "working_hours_end": "17:00:00",
        "max_daily_patients": 20,
    }, headers=headers)
    assert response.status_code == 201
    return user, response.json(), headers


def _create_patient(client, db_session):
    user, headers = _make_user(db_session, UserRole.patient)
    response = client.post("/patients", json={
        "user_id": str(user.id),
        "name": "Test Patient",
        "dob": "1990-01-01",
        "contact_info": "0000000000",
    }, headers=headers)
    assert response.status_code == 201
    return user, response.json(), headers


def _utc(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=CLINIC_TZ).astimezone(timezone.utc)


def _make_appointment(db_session, doctor, patient, when):
    appointment = Appointment(
        patient_id=uuid.UUID(patient["id"]),
        doctor_id=uuid.UUID(doctor["id"]),
        room_id=1,
        scheduled_time=when,
        status=AppointmentStatus.scheduled,
        urgency_level=3,
    )
    db_session.add(appointment)
    db_session.flush()
    return appointment


def _write_record(client, doctor_headers, appointment):
    response = client.post("/medical-records", json={
        "appointment_id": str(appointment.id),
        "notes": "Rest and fluids.",
    }, headers=doctor_headers)
    assert response.status_code == 201
    return response.json()


def _rows(db_session, user, action=None, target_id=None):
    query = db_session.query(AuditLog).filter(AuditLog.user_id == user.id)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    if target_id is not None:
        query = query.filter(AuditLog.target_id == uuid.UUID(str(target_id)))
    return query.all()


# --- Medical records ---

def test_creating_medical_record_is_logged(client, db_session):
    doctor_user, doctor, doctor_headers = _create_doctor(client, db_session)
    _, patient, _ = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 0)))

    record = _write_record(client, doctor_headers, appointment)

    rows = _rows(db_session, doctor_user, action="create", target_id=record["id"])
    assert len(rows) == 1
    assert rows[0].target_table == "medical_records"


def test_listing_medical_records_logs_one_read_per_record(client, db_session):
    doctor_user, doctor, doctor_headers = _create_doctor(client, db_session)
    _, patient, _ = _create_patient(client, db_session)
    first = _write_record(
        client, doctor_headers, _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 0)))
    )
    second = _write_record(
        client, doctor_headers, _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 20)))
    )

    response = client.get(
        "/medical-records", params={"patient_id": patient["id"]}, headers=doctor_headers
    )
    assert response.status_code == 200
    assert len(response.json()) == 2

    reads = _rows(db_session, doctor_user, action="read")
    assert len(reads) == 2
    assert {str(r.target_id) for r in reads} == {first["id"], second["id"]}


def test_listing_with_no_records_logs_nothing(client, db_session):
    patient_user, patient, patient_headers = _create_patient(client, db_session)

    response = client.get(
        "/medical-records", params={"patient_id": patient["id"]}, headers=patient_headers
    )
    assert response.status_code == 200
    assert response.json() == []
    assert _rows(db_session, patient_user) == []


def test_prescription_download_is_logged(client, db_session):
    _, doctor, doctor_headers = _create_doctor(client, db_session)
    patient_user, patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 0)))
    record = _write_record(client, doctor_headers, appointment)

    response = client.get(f"/documents/{appointment.id}/prescription", headers=patient_headers)
    assert response.status_code == 200

    assert len(_rows(db_session, patient_user, action="read", target_id=record["id"])) == 1


def test_denied_record_reads_are_not_logged(client, db_session):
    _, doctor, doctor_headers = _create_doctor(client, db_session)
    _, patient, _ = _create_patient(client, db_session)
    _write_record(
        client, doctor_headers, _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 0)))
    )

    other_patient_user, _, other_patient_headers = _create_patient(client, db_session)
    stranger_user, _, stranger_headers = _create_doctor(client, db_session)

    for user, headers in (
        (other_patient_user, other_patient_headers),
        (stranger_user, stranger_headers),
    ):
        response = client.get(
            "/medical-records", params={"patient_id": patient["id"]}, headers=headers
        )
        assert response.status_code == 403
        assert _rows(db_session, user) == []


# --- Appointments ---

def test_appointment_create_read_and_status_update_are_logged(client, db_session):
    doctor_user, doctor, doctor_headers = _create_doctor(client, db_session)
    patient_user, patient, patient_headers = _create_patient(client, db_session)

    created = client.post("/appointments", json={
        "patient_id": patient["id"],
        "doctor_id": doctor["id"],
        "room_id": 1,
        "scheduled_time": "2027-01-12T05:00:00Z",
        "urgency_level": 2,
    }, headers=patient_headers)
    assert created.status_code == 201
    appointment_id = created.json()["id"]

    assert client.get(f"/appointments/{appointment_id}", headers=patient_headers).status_code == 200
    update = client.patch(
        f"/appointments/{appointment_id}/status",
        json={"status": "in_progress"},
        headers=doctor_headers,
    )
    assert update.status_code == 200

    assert len(_rows(db_session, patient_user, action="create", target_id=appointment_id)) == 1
    assert len(_rows(db_session, patient_user, action="read", target_id=appointment_id)) == 1
    assert len(_rows(db_session, doctor_user, action="update", target_id=appointment_id)) == 1


def test_rejected_double_booking_is_not_logged(client, db_session):
    _, doctor, _ = _create_doctor(client, db_session)
    _, patient_a, headers_a = _create_patient(client, db_session)
    user_b, patient_b, headers_b = _create_patient(client, db_session)
    body = {
        "doctor_id": doctor["id"],
        "scheduled_time": "2027-01-12T05:00:00Z",
        "urgency_level": 2,
    }

    first = client.post(
        "/appointments", json={**body, "patient_id": patient_a["id"], "room_id": 1}, headers=headers_a
    )
    assert first.status_code == 201
    second = client.post(
        "/appointments", json={**body, "patient_id": patient_b["id"], "room_id": 2}, headers=headers_b
    )
    assert second.status_code == 409
    assert _rows(db_session, user_b) == []


def test_check_in_is_logged(client, db_session):
    _, doctor, _ = _create_doctor(client, db_session)
    patient_user, patient, patient_headers = _create_patient(client, db_session)
    noon_today = _utc(datetime.now(CLINIC_TZ).date(), time(12, 0))
    appointment = _make_appointment(db_session, doctor, patient, noon_today)

    response = client.post(
        "/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=patient_headers
    )
    assert response.status_code == 201

    assert len(_rows(db_session, patient_user, action="check_in", target_id=appointment.id)) == 1


def test_optimizer_logs_real_moves_only(client, db_session):
    admin_user, admin_headers = _make_user(db_session, UserRole.admin)
    # A specialization nobody else has, so the optimizer can only pick this doctor.
    _, doctor, _ = _create_doctor(
        client, db_session, specialization=f"Audit-{uuid.uuid4().hex[:6]}"
    )
    _, patient, _ = _create_patient(client, db_session)
    day = date(2027, 3, 15)
    late = _make_appointment(db_session, doctor, patient, _utc(day, time(16, 0)))

    first = client.post("/schedule/optimize", json={"date": day.isoformat()}, headers=admin_headers)
    assert first.status_code == 200
    assert len(_rows(db_session, admin_user, action="reschedule", target_id=late.id)) == 1

    # Already in the earliest slot, so a second run changes nothing and logs nothing new.
    second = client.post("/schedule/optimize", json={"date": day.isoformat()}, headers=admin_headers)
    assert second.status_code == 200
    assert len(_rows(db_session, admin_user, action="reschedule", target_id=late.id)) == 1


# --- GET /audit-logs ---

def test_audit_log_endpoint_is_admin_only(client, db_session):
    _, _, doctor_headers = _create_doctor(client, db_session)
    _, _, patient_headers = _create_patient(client, db_session)

    assert client.get("/audit-logs", headers=doctor_headers).status_code == 403
    assert client.get("/audit-logs", headers=patient_headers).status_code == 403
    assert client.get("/audit-logs").status_code in (401, 403)


def test_admin_can_filter_audit_log(client, db_session):
    _, admin_headers = _make_user(db_session, UserRole.admin)
    doctor_user, doctor, doctor_headers = _create_doctor(client, db_session)
    _, patient, _ = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 0)))
    record = _write_record(client, doctor_headers, appointment)
    client.get("/medical-records", params={"patient_id": patient["id"]}, headers=doctor_headers)

    base = {"user_id": str(doctor_user.id)}
    everything = client.get("/audit-logs", params=base, headers=admin_headers).json()
    assert everything["total"] == 2
    assert {item["action"] for item in everything["items"]} == {"create", "read"}
    assert everything["items"][0]["user_email"] == doctor_user.email
    assert everything["items"][0]["user_role"] == "doctor"

    reads = client.get(
        "/audit-logs", params={**base, "action": "read"}, headers=admin_headers
    ).json()
    assert reads["total"] == 1
    assert reads["items"][0]["target_id"] == record["id"]

    today = datetime.now(CLINIC_TZ).date().isoformat()
    on_today = client.get("/audit-logs", params={**base, "date": today}, headers=admin_headers)
    assert on_today.json()["total"] == 2
    long_ago = client.get("/audit-logs", params={**base, "date": "2000-01-01"}, headers=admin_headers)
    assert long_ago.json()["total"] == 0


def test_audit_log_pagination(client, db_session):
    _, admin_headers = _make_user(db_session, UserRole.admin)
    doctor_user, doctor, doctor_headers = _create_doctor(client, db_session)
    _, patient, _ = _create_patient(client, db_session)
    _write_record(
        client, doctor_headers, _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 0)))
    )
    _write_record(
        client, doctor_headers, _make_appointment(db_session, doctor, patient, _utc(DAY, time(10, 20)))
    )

    params = {"user_id": str(doctor_user.id), "limit": 1}
    page_one = client.get("/audit-logs", params={**params, "offset": 0}, headers=admin_headers).json()
    page_two = client.get("/audit-logs", params={**params, "offset": 1}, headers=admin_headers).json()

    assert page_one["total"] == page_two["total"] == 2
    assert len(page_one["items"]) == len(page_two["items"]) == 1
    assert page_one["items"][0]["id"] != page_two["items"][0]["id"]

    too_big = client.get("/audit-logs", params={"limit": 0}, headers=admin_headers)
    assert too_big.status_code == 422