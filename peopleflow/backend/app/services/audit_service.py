"""Audit logging service for security and compliance traceability."""

from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.operations import AuditLog


def record_audit_event(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[Any],
    summary: str,
    actor: Optional[User] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Append an immutable audit log entry within the active transaction."""
    log_entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_email=actor.email if actor else None,
        actor_role=actor.role.code if actor and actor.role else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        summary=summary[:300],
        details=details,
        ip_address=ip_address,
    )
    db.add(log_entry)
    return log_entry
