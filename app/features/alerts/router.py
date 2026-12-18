"""REST endpoints for listing alerts and acknowledging notifications."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.features.alerts.models import Notification
from app.features.alerts.notifier import cancel_escalation_task
from app.features.alerts.schemas import AlertAckResponse, NotificationResponse
from app.features.users.service import get_user_or_404

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("/{user_id}", response_model=list[NotificationResponse])
def list_alerts(
    user_id: int,
    unread_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    """Return notifications for a user ordered from newest to oldest."""
    get_user_or_404(db, user_id)
    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
    notifications = db.scalars(stmt).all()
    return [NotificationResponse.model_validate(item) for item in notifications]


@router.post("/{notification_id}/ack", response_model=AlertAckResponse)
def acknowledge_alert(notification_id: int, db: Session = Depends(get_db)) -> AlertAckResponse:
    """Mark a notification as read (ACK) and cancel any pending 112 escalation."""
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    notification.is_read = True
    db.commit()
    db.refresh(notification)

    cancel_escalation_task(notification.id)

    return AlertAckResponse(
        notification=NotificationResponse.model_validate(notification),
        message="Alert acknowledged; emergency escalation cancelled if pending",
    )
