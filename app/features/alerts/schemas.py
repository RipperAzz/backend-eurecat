"""Pydantic schemas for alerts and notification acknowledgements."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    """Notification record exposed to the Flutter app."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: str
    type: str
    content: str
    is_read: bool
    parent_notified: bool
    emergency_called: bool
    created_at: datetime


class AlertAckResponse(BaseModel):
    """Confirmation that an alert was acknowledged by user or parent/tutor."""

    notification: NotificationResponse
    message: str
