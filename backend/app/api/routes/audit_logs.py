import uuid
from datetime import date as date_type, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.config import settings
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.audit_log import AuditLogPage, AuditLogRead

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])

CLINIC_TZ = ZoneInfo(settings.CLINIC_TIMEZONE)


@router.get(
    "",
    response_model=AuditLogPage,
    dependencies=[Depends(require_role(UserRole.admin))],
)
def list_audit_logs(
    user_id: uuid.UUID | None = None,
    date: date_type | None = None,
    action: str | None = None,
    target_table: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog, User).join(User, User.id == AuditLog.user_id)

    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    if target_table is not None:
        query = query.filter(AuditLog.target_table == target_table)
    if date is not None:
        day_start = datetime.combine(date, time.min, tzinfo=CLINIC_TZ).astimezone(timezone.utc)
        day_end = datetime.combine(
            date + timedelta(days=1), time.min, tzinfo=CLINIC_TZ
        ).astimezone(timezone.utc)
        query = query.filter(AuditLog.timestamp >= day_start, AuditLog.timestamp < day_end)

    total = query.count()
    rows = (
        query.order_by(AuditLog.timestamp.desc(), AuditLog.id)
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [
        AuditLogRead(
            id=log.id,
            user_id=log.user_id,
            user_email=user.email,
            user_role=user.role,
            action=log.action,
            target_table=log.target_table,
            target_id=log.target_id,
            timestamp=log.timestamp,
        )
        for log, user in rows
    ]
    return AuditLogPage(items=items, total=total, limit=limit, offset=offset)