import json
import uuid
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.redis_client import redis_client

QUEUE_KEY_PREFIX = "queue"
CHANNEL_PREFIX = "queue_channel"
CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)

def _queue_key(doctor_id: uuid.UUID) -> str:
    return f"{QUEUE_KEY_PREFIX}:{doctor_id}"

def _purge_previous_days(doctor_id: uuid.UUID) -> None:
    """Drop entries checked in before today's clinic day.

    They belong to visits that were never started or closed. Without this, such a
    leftover sits at the front of the queue and pushes everyone else back."""
    day_start = datetime.combine(datetime.now(CLINIC_TZ).date(), time.min, tzinfo=CLINIC_TZ)
    redis_client.zremrangebyscore(_queue_key(doctor_id), "-inf", f"({day_start.timestamp()}")

def channel_name(doctor_id: uuid.UUID) -> str:
    return f"{CHANNEL_PREFIX}:{doctor_id}"


def get_position(doctor_id: uuid.UUID, patient_id: uuid.UUID) -> dict | None:
    """Position/wait estimate for a patient currently in the doctor's queue,
    or None if they're not in it (not checked in, or already removed)."""
    rank = redis_client.zrank(_queue_key(doctor_id), str(patient_id))
    if rank is None:
        return None
    position = rank + 1
    return {
        "position": position,
        "estimated_wait_minutes": position * settings.AVG_CONSULTATION_MINUTES,
    }


def check_in(
    doctor_id: uuid.UUID, patient_id: uuid.UUID, checked_in_at: datetime | None = None
) -> dict:
    """Place a patient in the doctor's queue, scored by check-in time.

    Postgres decides whether a check-in is allowed; this only places the patient.
    Re-adding an existing member just refreshes its score, so a stale entry from
    an earlier visit cannot block a new one. Everyone queued behind the patient
    is told their new position."""
    when = checked_in_at or datetime.now(timezone.utc)
    _purge_previous_days(doctor_id)
    redis_client.zadd(_queue_key(doctor_id), {str(patient_id): when.timestamp()})
    _publish_from(doctor_id, patient_id)
    return get_position(doctor_id, patient_id)


def remove_and_rebroadcast(doctor_id: uuid.UUID, patient_id: uuid.UUID) -> None:
    """Remove a patient from the waiting queue (their appointment moved past
    'scheduled') and push fresh positions to everyone still waiting behind them."""
    key = _queue_key(doctor_id)
    redis_client.zrem(key, str(patient_id))
    _purge_previous_days(doctor_id)

    remaining = redis_client.zrange(key, 0, -1)  # ascending by score = queue order
    for index, member in enumerate(remaining):
        position = index + 1
        position_data = {
            "position": position,
            "estimated_wait_minutes": position * settings.AVG_CONSULTATION_MINUTES,
        }
        _publish_position(doctor_id, uuid.UUID(member), position_data)


def _publish_position(doctor_id: uuid.UUID, patient_id: uuid.UUID, position_data: dict) -> None:
    message = {
        "type": "position_update",
        "patient_id": str(patient_id),
        **position_data,
    }
    redis_client.publish(channel_name(doctor_id), json.dumps(message))

def publish_visit_update(
    doctor_id: uuid.UUID, patient_id: uuid.UUID, appointment_id: uuid.UUID, status: str
) -> None:
    """Tell a patient their visit changed state (started, completed, no show).

    Sent on every status change, whether or not they were ever checked in, so a
    patient's screen never keeps showing a stale position."""
    message = {
        "type": "visit_update",
        "patient_id": str(patient_id),
        "appointment_id": str(appointment_id),
        "status": status,
    }
    redis_client.publish(channel_name(doctor_id), json.dumps(message))

def _publish_from(doctor_id: uuid.UUID, patient_id: uuid.UUID) -> None:
    """Publish the position of one queued patient and of everyone behind them."""
    members = redis_client.zrange(_queue_key(doctor_id), 0, -1)
    try:
        start = members.index(str(patient_id))
    except ValueError:
        return
    for index in range(start, len(members)):
        position = index + 1
        _publish_position(
            doctor_id,
            uuid.UUID(members[index]),
            {
                "position": position,
                "estimated_wait_minutes": position * settings.AVG_CONSULTATION_MINUTES,
            },
        )