import uuid
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
import json
from time import monotonic, sleep
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.core.redis_client import redis_client
from app.core.security import create_access_token
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus, UserRole
from app.models.user import User
from app.services import queue_manager
from app.api.routes.queue import initial_position_message, message_visible_to

CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)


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


def _create_doctor(client, db_session):
    user, headers = _make_user(db_session, UserRole.doctor)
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
    user, headers = _make_user(db_session, UserRole.patient)
    response = client.post("/patients", json={
        "user_id": str(user.id),
        "name": "Test Patient",
        "dob": "1990-01-01",
        "contact_info": "0000000000",
    }, headers=headers)
    assert response.status_code == 201
    return response.json(), headers


def _today_at_noon() -> datetime:
    today = datetime.now(CLINIC_TZ).date()
    return datetime.combine(today, time(12, 0), tzinfo=CLINIC_TZ).astimezone(timezone.utc)


def _make_appointment(db_session, doctor, patient, offset_minutes=0):
    appointment = Appointment(
        patient_id=uuid.UUID(patient["id"]),
        doctor_id=uuid.UUID(doctor["id"]),
        room_id=uuid.uuid4().int % 1_000_000 + 1000,  # unique per appointment: the room slot constraint is global and tests see real dev rows
        scheduled_time=_today_at_noon() + timedelta(minutes=offset_minutes),
        status=AppointmentStatus.scheduled,
        urgency_level=3,
    )
    db_session.add(appointment)
    db_session.flush()
    return appointment


def _leave_stale_entry(doctor, patient):
    # A leftover from an earlier visit: same doctor and patient, different appointment.
    queue_manager.check_in(uuid.UUID(doctor["id"]), uuid.UUID(patient["id"]))


def test_stale_redis_entry_does_not_count_as_checked_in(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _leave_stale_entry(doctor, patient)

    response = client.get(f"/queue/position/{appointment.id}", headers=patient_headers)
    assert response.status_code == 404


def test_checkin_succeeds_despite_stale_redis_entry(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _leave_stale_entry(doctor, patient)

    response = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=patient_headers)
    assert response.status_code == 201
    assert response.json()["position"] == 1

    position = client.get(f"/queue/position/{appointment.id}", headers=patient_headers)
    assert position.status_code == 200


def test_redis_loss_does_not_lose_or_duplicate_check_in(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)

    first = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=patient_headers)
    assert first.status_code == 201

    redis_client.flushdb()  # simulates a Redis restart; the test Redis is index 15

    position = client.get(f"/queue/position/{appointment.id}", headers=patient_headers)
    assert position.status_code == 200
    assert position.json()["position"] == 1

    again = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=patient_headers)
    assert again.status_code == 409


def test_other_patient_cannot_read_position(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    _, other_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)

    checkin = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=patient_headers)
    assert checkin.status_code == 201

    response = client.get(f"/queue/position/{appointment.id}", headers=other_headers)
    assert response.status_code == 404


def _token(headers) -> str:
    return headers["Authorization"].split(" ", 1)[1]


def _check_in(client, appointment, headers):
    response = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=headers)
    assert response.status_code == 201


def _set_status(client, appointment, new_status, headers):
    response = client.patch(
        f"/appointments/{appointment.id}/status", json={"status": new_status}, headers=headers
    )
    assert response.status_code == 200


def _read_until_visit_update(websocket):
    """Collect frames up to and including the first visit_update."""
    frames = []
    while True:
        frame = websocket.receive_json()
        frames.append(frame)
        if frame["type"] == "visit_update":
            return frames


def _read_until_position_update(websocket):
    """Collect frames up to and including the first position_update."""
    frames = []
    while True:
        frame = websocket.receive_json()
        frames.append(frame)
        if frame["type"] == "position_update":
            return frames


@pytest.mark.parametrize("new_status", ["in_progress", "no_show"])
def test_leaving_patient_gets_final_message_and_waiting_patient_moves_up(client, db_session, new_status):
    doctor, doctor_headers = _create_doctor(client, db_session)
    a, a_headers = _create_patient(client, db_session)
    b, b_headers = _create_patient(client, db_session)
    appt_a = _make_appointment(db_session, doctor, a)
    appt_b = _make_appointment(db_session, doctor, b, offset_minutes=20)
    _check_in(client, appt_a, a_headers)
    _check_in(client, appt_b, b_headers)

    url = f"/ws/queue/{doctor['id']}?token="
    with (
        client.websocket_connect(url + _token(a_headers)) as socket_a,
        client.websocket_connect(url + _token(b_headers)) as socket_b,
    ):
        assert socket_a.receive_json()["patient_id"] == a["id"]
        assert socket_b.receive_json()["patient_id"] == b["id"]

        _set_status(client, appt_a, new_status, doctor_headers)
        _set_status(client, appt_b, "in_progress", doctor_headers)  # b's own visit_update ends b's read
        frames_a = _read_until_visit_update(socket_a)
        frames_b = _read_until_visit_update(socket_b)

    assert frames_a == [{
        "type": "visit_update",
        "patient_id": a["id"],
        "appointment_id": str(appt_a.id),
        "status": new_status,
    }]
    moves = [f for f in frames_b if f["type"] == "position_update"]
    assert moves[-1]["position"] == 1


def test_completing_a_started_visit_sends_completed_message(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    a, a_headers = _create_patient(client, db_session)
    appt_a = _make_appointment(db_session, doctor, a)
    appt_next = _make_appointment(db_session, doctor, a, offset_minutes=40)
    _check_in(client, appt_a, a_headers)

    with client.websocket_connect(f"/ws/queue/{doctor['id']}?token={_token(a_headers)}") as websocket:
        websocket.receive_json()

        _set_status(client, appt_a, "in_progress", doctor_headers)
        _set_status(client, appt_a, "completed", doctor_headers)
        _check_in(client, appt_next, a_headers)  # a's own position update ends the read
        frames = _read_until_position_update(websocket)

    statuses = [f["status"] for f in frames if f["type"] == "visit_update"]
    assert statuses == ["in_progress", "completed"]


def test_denied_status_change_leaves_queue_untouched(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _check_in(client, appointment, patient_headers)

    denied = client.patch(
        f"/appointments/{appointment.id}/status", json={"status": "in_progress"}, headers=patient_headers
    )
    assert denied.status_code == 403

    position = client.get(f"/queue/position/{appointment.id}", headers=patient_headers)
    assert position.status_code == 200


def test_checkins_from_earlier_days_do_not_count_in_positions(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    ghost, _ = _create_patient(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)

    two_days_ago = datetime.now(timezone.utc) - timedelta(days=2)
    queue_manager.check_in(uuid.UUID(doctor["id"]), uuid.UUID(ghost["id"]), two_days_ago)

    response = client.post("/queue/checkin", json={"appointment_id": str(appointment.id)}, headers=patient_headers)
    assert response.status_code == 201
    assert response.json()["position"] == 1


def test_old_unfinished_visit_is_not_in_the_queue(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    old = _make_appointment(db_session, doctor, patient, offset_minutes=-24 * 60)
    old.checked_in_at = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.flush()

    response = client.get(f"/queue/position/{old.id}", headers=patient_headers)
    assert response.status_code == 404


def test_initial_message_ignores_stale_redis_entry(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, _ = _create_patient(client, db_session)
    _make_appointment(db_session, doctor, patient)  # never checked in
    _leave_stale_entry(doctor, patient)

    message = initial_position_message(db_session, uuid.UUID(doctor["id"]), uuid.UUID(patient["id"]))
    assert message is None


def test_initial_message_for_checked_in_patient_survives_redis_loss(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _check_in(client, appointment, patient_headers)
    doctor_id, patient_id = uuid.UUID(doctor["id"]), uuid.UUID(patient["id"])

    expected = {
        "type": "position_update",
        "patient_id": patient["id"],
        "position": 1,
        "estimated_wait_minutes": settings.AVG_CONSULTATION_MINUTES,
    }
    assert initial_position_message(db_session, doctor_id, patient_id) == expected

    redis_client.flushdb()  # simulates a Redis restart; the test Redis is index 15
    assert initial_position_message(db_session, doctor_id, patient_id) == expected


def test_initial_message_is_per_doctor(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    other_doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _check_in(client, appointment, patient_headers)

    message = initial_position_message(
        db_session, uuid.UUID(other_doctor["id"]), uuid.UUID(patient["id"])
    )
    assert message is None


def test_today_is_null_without_an_appointment_today(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    _make_appointment(db_session, doctor, patient, offset_minutes=-24 * 60)  # yesterday

    response = client.get("/queue/today", headers=patient_headers)
    assert response.status_code == 200
    assert response.json() is None


def test_today_not_checked_in_ignores_stale_redis_entry(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _leave_stale_entry(doctor, patient)

    body = client.get("/queue/today", headers=patient_headers).json()
    assert body["appointment_id"] == str(appointment.id)
    assert (body["status"], body["checked_in"], body["position"]) == ("scheduled", False, None)


def test_today_follows_the_visit_through_to_completion(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _check_in(client, appointment, patient_headers)

    waiting = client.get("/queue/today", headers=patient_headers).json()
    assert (waiting["status"], waiting["checked_in"], waiting["position"]) == ("scheduled", True, 1)

    _set_status(client, appointment, "in_progress", doctor_headers)
    started = client.get("/queue/today", headers=patient_headers).json()
    assert (started["status"], started["checked_in"], started["position"]) == ("in_progress", True, None)

    _set_status(client, appointment, "completed", doctor_headers)
    done = client.get("/queue/today", headers=patient_headers).json()
    assert (done["status"], done["position"]) == ("completed", None)


def test_today_prefers_started_visit_then_next_waiting_one(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    first = _make_appointment(db_session, doctor, patient)
    second = _make_appointment(db_session, doctor, patient, offset_minutes=20)
    _check_in(client, first, patient_headers)
    _check_in(client, second, patient_headers)

    _set_status(client, first, "in_progress", doctor_headers)
    body = client.get("/queue/today", headers=patient_headers).json()
    assert body["appointment_id"] == str(first.id)
    assert body["status"] == "in_progress"

    _set_status(client, first, "completed", doctor_headers)
    body = client.get("/queue/today", headers=patient_headers).json()
    assert body["appointment_id"] == str(second.id)
    assert (body["status"], body["position"]) == ("scheduled", 1)


def test_today_is_patient_only(client, db_session):
    _, doctor_headers = _create_doctor(client, db_session)
    response = client.get("/queue/today", headers=doctor_headers)
    assert response.status_code == 403


def test_today_does_not_show_another_patients_visit(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, _ = _create_patient(client, db_session)
    _, other_headers = _create_patient(client, db_session)
    _make_appointment(db_session, doctor, patient)

    response = client.get("/queue/today", headers=other_headers)
    assert response.status_code == 200
    assert response.json() is None


def _frame(patient_id) -> str:
    return json.dumps(
        {"type": "position_update", "patient_id": str(patient_id), "position": 1, "estimated_wait_minutes": 15}
    )


def test_patient_sees_only_own_messages():
    own, other = uuid.uuid4(), uuid.uuid4()
    assert message_visible_to(UserRole.patient, own, _frame(own)) is True
    assert message_visible_to(UserRole.patient, own, _frame(other)) is False


def test_patient_without_profile_sees_nothing():
    assert message_visible_to(UserRole.patient, None, _frame(uuid.uuid4())) is False


def test_doctor_and_admin_see_the_whole_channel():
    someone = uuid.uuid4()
    assert message_visible_to(UserRole.doctor, None, _frame(someone)) is True
    assert message_visible_to(UserRole.admin, None, _frame(someone)) is True


def test_websocket_never_delivers_another_patients_messages(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    a, a_headers = _create_patient(client, db_session)
    b, b_headers = _create_patient(client, db_session)
    appt_a = _make_appointment(db_session, doctor, a)
    appt_b = _make_appointment(db_session, doctor, b, offset_minutes=20)
    _check_in(client, appt_b, b_headers)

    with client.websocket_connect(f"/ws/queue/{doctor['id']}?token={_token(b_headers)}") as websocket:
        websocket.receive_json()  # b's own first message, which also means the socket is subscribed

        _check_in(client, appt_a, a_headers)
        _set_status(client, appt_a, "in_progress", doctor_headers)
        _set_status(client, appt_b, "in_progress", doctor_headers)  # b's visit_update ends the read

        frames = []
        while True:
            frame = websocket.receive_json()
            frames.append(frame)
            if frame["type"] == "visit_update":
                break

    assert frames[-1]["appointment_id"] == str(appt_b.id)
    assert all(f["patient_id"] == b["id"] for f in frames)


def test_appointment_read_exposes_check_in_time(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)

    before = client.get(f"/appointments/{appointment.id}", headers=patient_headers)
    assert before.status_code == 200
    assert before.json()["checked_in_at"] is None

    _check_in(client, appointment, patient_headers)
    after = client.get(f"/appointments/{appointment.id}", headers=patient_headers)
    assert after.json()["checked_in_at"] is not None


def test_other_patient_cannot_read_an_appointment_or_its_check_in_time(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    _, other_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    _check_in(client, appointment, patient_headers)

    response = client.get(f"/appointments/{appointment.id}", headers=other_headers)
    assert response.status_code == 403


def test_doctor_list_can_be_limited_to_the_clinic_day(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    patient, _ = _create_patient(client, db_session)
    later = _make_appointment(db_session, doctor, patient, offset_minutes=20)
    earlier = _make_appointment(db_session, doctor, patient)
    yesterday = _make_appointment(db_session, doctor, patient, offset_minutes=-24 * 60)
    tomorrow = _make_appointment(db_session, doctor, patient, offset_minutes=24 * 60)

    today_only = client.get("/doctors/me/appointments?today=true", headers=doctor_headers)
    assert today_only.status_code == 200
    assert [a["id"] for a in today_only.json()] == [str(earlier.id), str(later.id)]

    everything = client.get("/doctors/me/appointments", headers=doctor_headers)
    assert {a["id"] for a in everything.json()} == {str(x.id) for x in (earlier, later, yesterday, tomorrow)}


def test_doctor_list_shows_who_has_checked_in(client, db_session):
    doctor, doctor_headers = _create_doctor(client, db_session)
    a, a_headers = _create_patient(client, db_session)
    b, _ = _create_patient(client, db_session)
    appt_a = _make_appointment(db_session, doctor, a)
    appt_b = _make_appointment(db_session, doctor, b, offset_minutes=20)
    _check_in(client, appt_a, a_headers)

    response = client.get("/doctors/me/appointments?today=true", headers=doctor_headers)
    rows = {row["id"]: row for row in response.json()}
    assert rows[str(appt_a.id)]["checked_in_at"] is not None
    assert rows[str(appt_b.id)]["checked_in_at"] is None


def test_doctor_list_excludes_other_doctors_and_is_doctor_only(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    _, other_headers = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    _make_appointment(db_session, doctor, patient)

    other = client.get("/doctors/me/appointments?today=true", headers=other_headers)
    assert other.status_code == 200
    assert other.json() == []

    denied = client.get("/doctors/me/appointments?today=true", headers=patient_headers)
    assert denied.status_code == 403


def _wait_until_subscribed(doctor_id, timeout=5.0):
    """A doctor or admin socket gets no first message, so poll Redis until the server has subscribed."""
    channel = queue_manager.channel_name(uuid.UUID(doctor_id))
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if redis_client.pubsub_numsub(channel)[0][1] >= 1:
            return
        sleep(0.05)
    raise AssertionError("the socket never subscribed to the doctor's channel")


@pytest.mark.parametrize("viewer", ["doctor", "admin"])
def test_staff_socket_receives_patient_check_in(client, db_session, viewer):
    doctor, doctor_headers = _create_doctor(client, db_session)
    patient, patient_headers = _create_patient(client, db_session)
    appointment = _make_appointment(db_session, doctor, patient)
    viewer_headers = doctor_headers if viewer == "doctor" else _make_user(db_session, UserRole.admin)[1]

    with client.websocket_connect(f"/ws/queue/{doctor['id']}?token={_token(viewer_headers)}") as websocket:
        _wait_until_subscribed(doctor["id"])

        _check_in(client, appointment, patient_headers)
        frames = _read_until_position_update(websocket)

    assert frames[-1]["patient_id"] == patient["id"]
    assert frames[-1]["position"] == 1


def test_other_doctor_cannot_listen_to_this_doctors_queue(client, db_session):
    doctor, _ = _create_doctor(client, db_session)
    _, other_headers = _create_doctor(client, db_session)

    with pytest.raises(WebSocketDisconnect) as refused:
        with client.websocket_connect(f"/ws/queue/{doctor['id']}?token={_token(other_headers)}"):
            pass
    assert refused.value.code == 1008