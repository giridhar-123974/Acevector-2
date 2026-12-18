"""Notification dispatch service supporting in-app alerts and email adapters."""

import smtplib
from email.message import EmailMessage
from typing import Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.auth import User
from app.models.operations import Notification, NotificationPreference

logger = get_logger("peopleflow.notifications")


def get_or_create_preferences(db: Session, user_id: int) -> NotificationPreference:
    pref = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()
    if not pref:
        pref = NotificationPreference(user_id=user_id)
        db.add(pref)
        db.flush()
    return pref


def _send_email_if_configured(recipient_email: str, subject: str, body: str) -> str:
    """Send email via SMTP when configured; otherwise return simulated mock status."""
    if not settings.SMTP_HOST or not settings.SMTP_USER:
        logger.info("Simulated email notification to %s: %s", recipient_email, subject)
        return "mock_sent"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = recipient_email
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return "sent"
    except Exception as exc:
        logger.warning("SMTP delivery failed for %s: %s", recipient_email, exc)
        return "failed"


def create_notification(
    db: Session,
    *,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
) -> Optional[Notification]:
    """Create an in-app notification and optionally dispatch email per user preferences."""
    pref = get_or_create_preferences(db, user_id)

    if event_type == "assignment" and not pref.notify_on_assignment:
        return None
    if event_type in {"approval_required", "approved", "rejected"} and not pref.notify_on_approval:
        return None
    if event_type == "status_update" and not pref.notify_on_status_change:
        return None
    if event_type == "overdue" and not pref.notify_on_overdue:
        return None
    if event_type == "onboarding" and not pref.notify_on_onboarding:
        return None

    if not pref.in_app_enabled and not pref.email_enabled:
        return None

    user = db.query(User).filter(User.id == user_id).first()
    email_status = "skipped"
    channel = "in_app"

    if pref.email_enabled and user:
        email_status = _send_email_if_configured(user.email, f"[PeopleFlow] {title}", message)
        channel = "both" if pref.in_app_enabled else "email"

    notification = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title[:200],
        message=message,
        channel=channel,
        entity_type=entity_type,
        entity_id=entity_id,
        email_delivery_status=email_status,
    )
    db.add(notification)
    return notification
