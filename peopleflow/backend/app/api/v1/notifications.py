"""In-app notifications and user preference endpoints."""

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db, transactional_session
from app.core.exceptions import NotFoundError
from app.models.auth import User
from app.models.operations import Notification
from app.schemas.operations import NotificationOut, NotificationPrefUpdate
from app.services.notification_service import get_or_create_preferences

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    items = query.order_by(Notification.created_at.desc()).limit(100).all()
    return [NotificationOut.model_validate(n) for n in items]


@router.get("/unread-count")
def unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )
    return {"unread_count": count}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise NotFoundError("Notification")
    with transactional_session(db):
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
    db.refresh(notif)
    return NotificationOut.model_validate(notif)


@router.post("/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    with transactional_session(db):
        (
            db.query(Notification)
            .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
            .update({"is_read": True, "read_at": now})
        )
    return {"message": "All notifications marked as read."}


@router.get("/preferences")
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = get_or_create_preferences(db, current_user.id)
    db.commit()
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "notify_on_assignment": pref.notify_on_assignment,
        "notify_on_approval": pref.notify_on_approval,
        "notify_on_status_change": pref.notify_on_status_change,
        "notify_on_overdue": pref.notify_on_overdue,
        "notify_on_onboarding": pref.notify_on_onboarding,
    }


@router.patch("/preferences")
def update_preferences(
    payload: NotificationPrefUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = get_or_create_preferences(db, current_user.id)
    updates = payload.model_dump(exclude_unset=True)
    with transactional_session(db):
        for k, v in updates.items():
            setattr(pref, k, v)
    db.refresh(pref)
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "notify_on_assignment": pref.notify_on_assignment,
        "notify_on_approval": pref.notify_on_approval,
        "notify_on_status_change": pref.notify_on_status_change,
        "notify_on_overdue": pref.notify_on_overdue,
        "notify_on_onboarding": pref.notify_on_onboarding,
    }
