import uuid
from datetime import datetime, timezone, timedelta, time
import json
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo

from app.api.deps import require_role
from app.core.redis_client import get_async_redis
from app.core.security import decode_access_token
from app.core.config import settings
from app.db.session import get_db
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.enums import AppointmentStatus, UserRole
from app.models.patient import Patient
from app.models.user import User
from app.schemas.queue import CheckInRequest, QueuePositionResponse, TodayVisitResponse
from app.services import queue_manager
from app.services.audit import AuditAction, log_access

router = APIRouter(tags=["queue"])
CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)

def _clinic_day_bounds() -> tuple[datetime, datetime]:
    today = datetime.now(CLINIC_TZ).date()
    start = datetime.combine(today, time.min, tzinfo=CLINIC_TZ)
    end = datetime.combine(today + timedelta(days=1), time.min, tzinfo=CLINIC_TZ)
    return start, end


def _live_position(appointment: Appointment) -> dict:
    """Position for a checked-in, still scheduled appointment.

    Redis is a cache of what Postgres knows: if the entry is missing, rebuild it
    from checked_in_at."""
    position_data = queue_manager.get_position(appointment.doctor_id, appointment.patient_id)
    if position_data is None:
        position_data = queue_manager.check_in(
            appointment.doctor_id, appointment.patient_id, appointment.checked_in_at
        )
    return position_data

@router.post("/queue/checkin", response_model=QueuePositionResponse, status_code=201)
def check_in(
    body: CheckInRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.patient, UserRole.admin)),
):
    appointment = db.query(Appointment).filter(Appointment.id == body.appointment_id).first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if current_user.role == UserRole.patient:
        patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
        if not patient or appointment.patient_id != patient.id:
            raise HTTPException(status_code=404, detail="Appointment not found")

    if appointment.status != AppointmentStatus.scheduled:
        raise HTTPException(status_code=400, detail="Appointment is not in a checkable-in state")

    today = datetime.now(CLINIC_TZ).date()
    if appointment.scheduled_time.astimezone(CLINIC_TZ).date() != today:
        raise HTTPException(status_code=400, detail="Check-in is only allowed on the day of the appointment")

    if appointment.checked_in_at is not None:
        raise HTTPException(status_code=409, detail="Already checked in")
    appointment.checked_in_at = datetime.now(timezone.utc)
    log_access(db, current_user, AuditAction.check_in, Appointment.__tablename__, [appointment.id])
    db.commit()

    position_data = queue_manager.check_in(
        appointment.doctor_id, appointment.patient_id, appointment.checked_in_at
    )

    return QueuePositionResponse(patient_id=appointment.patient_id, **position_data)

@router.get("/queue/position/{appointment_id}", response_model=QueuePositionResponse)
def get_queue_position(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.patient, UserRole.admin)),
):
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if current_user.role == UserRole.patient:
        patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
        if not patient or appointment.patient_id != patient.id:
            raise HTTPException(status_code=404, detail="Appointment not found")

    same_day = appointment.scheduled_time.astimezone(CLINIC_TZ).date() == datetime.now(CLINIC_TZ).date()
    if appointment.status != AppointmentStatus.scheduled or appointment.checked_in_at is None or not same_day:
        raise HTTPException(status_code=404, detail="Not checked in")

    position_data = _live_position(appointment)
    return QueuePositionResponse(patient_id=appointment.patient_id, **position_data)

@router.get("/queue/today", response_model=TodayVisitResponse | None)
def get_today_visit(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.patient)),
):
    """The patient's visit for today (clinic date) and where it stands, or null."""
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        return None

    day_start, day_end = _clinic_day_bounds()
    appointments = (
        db.query(Appointment)
        .filter(
            Appointment.patient_id == patient.id,
            Appointment.scheduled_time >= day_start,
            Appointment.scheduled_time < day_end,
        )
        .all()
    )
    if not appointments:
        return None

    def priority(a: Appointment):
        timestamp = a.scheduled_time.timestamp()
        if a.status == AppointmentStatus.in_progress:
            return (0, timestamp)
        if a.status == AppointmentStatus.scheduled and a.checked_in_at is not None:
            return (1, timestamp)
        if a.status == AppointmentStatus.scheduled:
            return (2, timestamp)
        return (3, -timestamp)

    visit = min(appointments, key=priority)
    waiting = visit.status == AppointmentStatus.scheduled and visit.checked_in_at is not None
    position_data = _live_position(visit) if waiting else {}
    return TodayVisitResponse(
        appointment_id=visit.id,
        doctor_id=visit.doctor_id,
        scheduled_time=visit.scheduled_time,
        status=visit.status,
        checked_in=visit.checked_in_at is not None,
        **position_data,
    )

def initial_position_message(db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID) -> dict | None:
    """The position message a patient gets on connecting, or None.

    Postgres decides: the patient needs a checked-in, still scheduled appointment
    with this doctor today. Redis only supplies the position, so a leftover entry
    from an earlier visit never shows up as a position."""
    day_start, day_end = _clinic_day_bounds()
    appointment = (
        db.query(Appointment)
        .filter(
            Appointment.patient_id == patient_id,
            Appointment.doctor_id == doctor_id,
            Appointment.status == AppointmentStatus.scheduled,
            Appointment.checked_in_at.is_not(None),
            Appointment.scheduled_time >= day_start,
            Appointment.scheduled_time < day_end,
        )
        .order_by(Appointment.checked_in_at)
        .first()
    )
    if appointment is None:
        return None

    position_data = _live_position(appointment)
    return {"type": "position_update", "patient_id": str(patient_id), **position_data}

def message_visible_to(role: UserRole, patient_id: uuid.UUID | None, raw_message: str) -> bool:
    """Doctors and admins see the whole channel; a patient sees only their own messages."""
    if role != UserRole.patient:
        return True
    return patient_id is not None and json.loads(raw_message).get("patient_id") == str(patient_id)

@router.websocket("/ws/queue/{doctor_id}")
async def queue_websocket(
    websocket: WebSocket,
    doctor_id: uuid.UUID,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        payload = decode_access_token(token)
    except ValueError:
        await websocket.close(code=1008)
        return

    # Decide who is connecting using database calls only, with no await in between, and hand
    # the connection back before the first await. A connection held across an await can
    # block the event loop while it waits for a free one, and the handlers that hold the
    # connections need that same loop to continue, so every socket stalls.
    user = db.query(User).filter(User.id == uuid.UUID(payload["sub"])).first()
    role = UserRole(payload["role"])
    patient_id: uuid.UUID | None = None
    allowed = user is not None

    if allowed and role == UserRole.doctor:
        doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        allowed = doctor is not None and doctor.id == doctor_id
    elif allowed and role == UserRole.patient:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        patient_id = patient.id if patient else None
    db.commit()

    if not allowed:
        await websocket.close(code=1008)
        return

    await websocket.accept()

    # Subscribe before sending the first message, so an update published
    # in between cannot be lost.
    async_redis = get_async_redis()
    pubsub = async_redis.pubsub()
    channel = queue_manager.channel_name(doctor_id)
    await pubsub.subscribe(channel)

    try:
        first_message = None
        if patient_id is not None:
            first_message = initial_position_message(db, doctor_id, patient_id)

        # The database is not needed again, and this socket may stay open for a long time.
        # Ending the transaction hands the connection back to the pool. Otherwise every
        # open socket would hold one.
        db.commit()

        if first_message is not None:
            await websocket.send_json(first_message)

        async def forward_messages() -> None:
            async for message in pubsub.listen():
                if message["type"] == "message" and message_visible_to(role, patient_id, message["data"]):
                    await websocket.send_text(message["data"])

        async def wait_for_disconnect() -> None:
            # Nothing the client sends is used. Reading is how a closed tab is noticed.
            # Without it the socket stays open until the next send to it fails.
            while True:
                incoming = await websocket.receive()
                if incoming["type"] == "websocket.disconnect":
                    return

        forwarder = asyncio.create_task(forward_messages())
        watcher = asyncio.create_task(wait_for_disconnect())
        try:
            await asyncio.wait({forwarder, watcher}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            forwarder.cancel()
            watcher.cancel()
            results = await asyncio.gather(forwarder, watcher, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception) and not isinstance(result, WebSocketDisconnect):
                raise result
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
        await async_redis.aclose()