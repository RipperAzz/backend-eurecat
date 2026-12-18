"""Pydantic schemas for wearable telemetry ingestion and queries."""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.features.alerts.schemas import NotificationResponse
from app.features.telemetry.models import ActivityLevel


class TelemetryReadingCreate(BaseModel):
    """Incoming sensor reading from satellite/radio link or simulator."""

    user_id: int
    temp_c: float = Field(..., ge=25.0, le=45.0, description="Body temperature in °C (TMP117)")
    hr_bpm: int = Field(..., ge=20, le=260, description="Heart rate in BPM (MAX30001)")
    resp_rpm: int = Field(..., ge=0, le=80, description="Respiratory rate in RPM (MAX30001 BioZ)")
    bioz_ohm: float = Field(..., ge=50.0, le=2000.0, description="Bioimpedance in Ohms")
    activity_level: ActivityLevel = ActivityLevel.rest
    steps_per_min: int = Field(default=0, ge=0, le=300)
    fall_detected: bool = False
    battery_pct: int = Field(default=100, ge=0, le=100)
    measured_at: datetime | None = None
    parent_reachable: bool = Field(
        default=True,
        description="Simulation flag: if False on RED alert, immediately escalates to mock 112",
    )

    @field_validator("measured_at")
    @classmethod
    def normalize_measured_at(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class TelemetryReadingResponse(BaseModel):
    """Persisted sensor reading returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    temp_c: float
    hr_bpm: int
    resp_rpm: int
    bioz_ohm: float
    activity_level: str
    steps_per_min: int
    fall_detected: bool
    battery_pct: int
    status: str
    measured_at: datetime
    received_at: datetime


class TelemetryIngestResponse(BaseModel):
    """Result of ingesting a reading and running the alert state engine."""

    reading: TelemetryReadingResponse
    status: str
    reason: str
    notification_id: int | None = None
    emergency_called: bool = False


class LatestTelemetryResponse(BaseModel):
    """HTTP fallback payload containing the latest reading and current status."""

    user_id: int
    current_status: str
    reading: TelemetryReadingResponse | None = None
    unread_alerts_count: int = 0
    active_alert: NotificationResponse | None = None
