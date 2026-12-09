import uuid

from pydantic import BaseModel
from datetime import datetime

from app.models.enums import AppointmentStatus

class CheckInRequest(BaseModel):
    appointment_id: uuid.UUID


class QueuePositionResponse(BaseModel):
    patient_id: uuid.UUID
    position: int
    estimated_wait_minutes: int


class TodayVisitResponse(BaseModel):
    appointment_id: uuid.UUID
    doctor_id: uuid.UUID
    scheduled_time: datetime
    status: AppointmentStatus
    checked_in: bool
    position: int | None = None
    estimated_wait_minutes: int | None = None