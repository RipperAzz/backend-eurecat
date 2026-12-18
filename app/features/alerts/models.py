"""SQLAlchemy model and enums for health status notifications."""

from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import utc_now
from app.core.database import Base


class AlertStatus(str, Enum):
    """Unified traffic-light health states shared with the Flutter app."""

    green = "green"
    blue = "blue"
    amber = "amber"
    red = "red"


class NotificationType(str, Enum):
    """Categorized alert and notification event types."""

    INFO = "INFO"
    WARNING = "WARNING"
    DEHYDRATION = "DEHYDRATION"
    EMERGENCY = "EMERGENCY"
    EMERGENCY_ESCALATED_112 = "EMERGENCY_ESCALATED_112"


class Notification(Base):
    """Alert or informational notification generated for a user or their tutors."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=AlertStatus.green.value)
    type: Mapped[str] = mapped_column(String(40), nullable=False, default=NotificationType.INFO.value)
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    parent_notified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    emergency_called: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
