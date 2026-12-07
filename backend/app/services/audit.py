import uuid
from collections.abc import Iterable
from enum import Enum
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


class AuditAction(str, Enum):
    read = "read"
    create = "create"
    update = "update"
    check_in = "check_in"
    reschedule = "reschedule"


def log_access(
    db: Session,
    user: User,
    action: AuditAction,
    target_table: str,
    target_ids: Iterable[uuid.UUID],
) -> None:
    """Stage one audit row per target id. Does not commit.

    The caller commits, so the audit rows land in the same transaction as the
    change, or in the same commit that releases the data on a read.
    """
    db.add_all(
        [
            AuditLog(
                user_id=user.id,
                action=action.value,
                target_table=target_table,
                target_id=target_id,
            )
            for target_id in target_ids
        ]
    )