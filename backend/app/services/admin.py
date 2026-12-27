"""What administrators may do. Reads of people and every action leave an audit row."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models import AuditRow, User


def audit(
    db: Session,
    admin: User,
    action: str,
    target_type: str,
    target_id: uuid.UUID | None,
    note: str | None = None,
) -> None:
    db.add(
        AuditRow(
            admin_id=admin.id,
            admin_name=f"{admin.first_name} {admin.last_name}".strip(),
            action=action,
            target_type=target_type,
            target_id=target_id,
            note=note,
        )
    )
