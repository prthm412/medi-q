import random
import uuid
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis_client import redis_client
from app.db.seed import SEED_DOCTORS, SEED_PATIENTS, apply_seed, seed_emails
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.doctor import Doctor
from app.models.enums import AppointmentStatus
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.user import User

CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)

DEMO_DOCTOR_EMAIL = "dr.sharma@mediq.dev"
# (patient email, minutes after 10:00 clinic time, urgency)
TODAY_APPOINTMENTS = [
    ("patient2@mediq.dev", 0, 2),
    ("patient3@mediq.dev", 20, 4),
    ("patient4@mediq.dev", 40, 3),
]
HISTORY_DAYS = 29
SLOT_MINUTES = 20
NOTES = [
    "Routine check-up. Vitals normal. Advised rest and fluids.",
    "Follow-up visit. Symptoms improving. Continue current medication for one week.",
    "Mild seasonal allergy. Antihistamine prescribed, review if symptoms persist.",
    "Blood pressure slightly raised. Advised less salt and a review in two weeks.",
    "Cough for five days. Chest clear. Short course of cough syrup prescribed.",
    "Annual health review completed. No concerns. Next review in twelve months.",
]
# Arbitrary number that names the "refresh the demo" lock in Postgres.
DEMO_REFRESH_LOCK = 7_341_902


def _create_today_appointments(db: Session) -> None:
    today = datetime.now(CLINIC_TZ).date()
    doctor = (
        db.query(Doctor).join(User, Doctor.user_id == User.id).filter(User.email == DEMO_DOCTOR_EMAIL).one()
    )
    for email, offset, urgency in TODAY_APPOINTMENTS:
        patient = db.query(Patient).join(User, Patient.user_id == User.id).filter(User.email == email).one()
        start = datetime.combine(today, time(10, 0), tzinfo=CLINIC_TZ) + timedelta(minutes=offset)
        db.add(Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            room_id=1,
            scheduled_time=start.astimezone(timezone.utc),
            status=AppointmentStatus.scheduled,
            urgency_level=urgency,
        ))
    db.flush()


def _clear_queue_keys() -> None:
    for key in redis_client.scan_iter("queue:*"):
        redis_client.delete(key)


def _create_history(db: Session) -> None:
    """Past completed and no-show visits, so the analytics are not empty. Fixed seed, so every reset looks alike."""
    rng = random.Random(2024)
    today = datetime.now(CLINIC_TZ).date()
    patients = (
        db.query(Patient)
        .join(User, Patient.user_id == User.id)
        .filter(User.email.in_([p["email"] for p in SEED_PATIENTS]))
        .order_by(User.email)
        .all()
    )

    for room, seed_doctor in enumerate(SEED_DOCTORS, start=1):
        doctor = (
            db.query(Doctor).join(User, Doctor.user_id == User.id).filter(User.email == seed_doctor["email"]).one()
        )
        window = datetime.combine(today, doctor.working_hours_end) - datetime.combine(today, doctor.working_hours_start)
        slots = int(window.total_seconds() // (SLOT_MINUTES * 60))
        low = round(0.35 * doctor.max_daily_patients)
        high = round(0.70 * doctor.max_daily_patients)

        for days_ago in range(HISTORY_DAYS, 0, -1):
            day = today - timedelta(days=days_ago)
            if day.weekday() == 6:  # the clinic is closed on Sundays
                continue
            for slot in sorted(rng.sample(range(slots), min(rng.randint(low, high), slots))):
                start = datetime.combine(day, doctor.working_hours_start, tzinfo=CLINIC_TZ) + timedelta(
                    minutes=SLOT_MINUTES * slot
                )
                patient = rng.choice(patients)
                showed_up = rng.random() < 0.88
                appointment = Appointment(
                    id=uuid.uuid4(),
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                    room_id=room,
                    scheduled_time=start.astimezone(timezone.utc),
                    status=AppointmentStatus.completed if showed_up else AppointmentStatus.no_show,
                    urgency_level=rng.randint(1, 5),
                )
                if showed_up:
                    checked_in = start - timedelta(minutes=rng.randint(0, 12))
                    appointment.checked_in_at = checked_in.astimezone(timezone.utc)
                    appointment.started_at = (checked_in + timedelta(minutes=rng.randint(4, 38))).astimezone(
                        timezone.utc
                    )
                db.add(appointment)
                if showed_up:
                    db.add(MedicalRecord(
                        appointment_id=appointment.id,
                        patient_id=patient.id,
                        doctor_id=doctor.id,
                        notes=rng.choice(NOTES),
                    ))
    db.flush()


def reset_demo_data(db: Session) -> None:
    db.query(MedicalRecord).delete(synchronize_session=False)
    db.query(Appointment).delete(synchronize_session=False)
    db.query(AuditLog).delete(synchronize_session=False)

    extra_ids = [row[0] for row in db.query(User.id).filter(User.email.not_in(seed_emails()))]
    if extra_ids:
        db.query(Patient).filter(Patient.user_id.in_(extra_ids)).delete(synchronize_session=False)
        db.query(Doctor).filter(Doctor.user_id.in_(extra_ids)).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(extra_ids)).delete(synchronize_session=False)

    apply_seed(db, restore=True)
    _create_today_appointments(db)
    _create_history(db)
    db.commit()
    _clear_queue_keys()


def _clinic_today_bounds() -> tuple[datetime, datetime]:
    today = datetime.now(CLINIC_TZ).date()
    start = datetime.combine(today, time.min, tzinfo=CLINIC_TZ)
    end = datetime.combine(today + timedelta(days=1), time.min, tzinfo=CLINIC_TZ)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _demo_doctor_has_visits_today(db: Session) -> bool:
    start, end = _clinic_today_bounds()
    found = (
        db.query(Appointment.id)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .join(User, Doctor.user_id == User.id)
        .filter(
            User.email == DEMO_DOCTOR_EMAIL,
            Appointment.scheduled_time >= start,
            Appointment.scheduled_time < end,
        )
        .first()
    )
    return found is not None


def ensure_demo_fresh(db: Session) -> bool:
    """Reset the demo only if the demo doctor has no visits today. Returns whether it reset."""
    # The lock covers the check and the reset together. A second caller waits here, then sees
    # the fresh data and does nothing. The commit below (or inside the reset) releases the lock.
    db.execute(text("select pg_advisory_xact_lock(:key)"), {"key": DEMO_REFRESH_LOCK})
    if _demo_doctor_has_visits_today(db):
        db.commit()
        return False
    reset_demo_data(db)
    return True