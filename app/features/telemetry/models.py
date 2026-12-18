"""SQLAlchemy model for wearable sensor readings."""

from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import utc_now
from app.core.database import Base


class ActivityLevel(str, Enum):
    """Physical activity levels detected by the LIS2DW12 accelerometer."""

    rest = "rest"
    light = "light"
    moderate = "moderate"
    high = "high"


class SensorReading(Base):
    """Single telemetry snapshot transmitted from the wearable bracelet."""

    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    hr_bpm: Mapped[int] = mapped_column(Integer, nullable=False)
    resp_rpm: Mapped[int] = mapped_column(Integer, nullable=False)
    bioz_ohm: Mapped[float] = mapped_column(Float, nullable=False)
    activity_level: Mapped[str] = mapped_column(String(20), nullable=False, default=ActivityLevel.rest.value)
    steps_per_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fall_detected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    battery_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="green")
    measured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
