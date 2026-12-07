import uuid
from datetime import datetime
from pydantic import BaseModel

from app.models.enums import UserRole


class AuditLogRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_email: str
    user_role: UserRole
    action: str
    target_table: str
    target_id: uuid.UUID
    timestamp: datetime


class AuditLogPage(BaseModel):
    items: list[AuditLogRead]
    total: int
    limit: int
    offset: int