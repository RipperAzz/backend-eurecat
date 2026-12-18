"""Telemetry ingestion, state evaluation orchestration, and history queries."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import utc_now
from app.features.alerts.engine import evaluate_reading
from app.features.alerts.models import AlertStatus, Notification
from app.features.alerts.notifier import dispatch_alert
from app.features.alerts.schemas import NotificationResponse
from app.features.telemetry.models import SensorReading
from app.features.telemetry.schemas import (
    LatestTelemetryResponse,
    TelemetryIngestResponse,
    TelemetryReadingCreate,
    TelemetryReadingResponse,
)
from app.features.users.service import get_user_or_404


async def ingest_reading(db: Session, payload: TelemetryReadingCreate) -> TelemetryIngestResponse:
    """Persist an incoming sensor reading, evaluate health status, and dispatch alerts."""
    user = get_user_or_404(db, payload.user_id)

    recent_stmt = (
        select(SensorReading)
        .where(SensorReading.user_id == user.id)
        .order_by(SensorReading.measured_at.desc(), SensorReading.id.desc())
        .limit(5)
    )
    recent_readings = list(db.scalars(recent_stmt).all())

    now = utc_now()
    reading = SensorReading(
        user_id=user.id,
        temp_c=payload.temp_c,
        hr_bpm=payload.hr_bpm,
        resp_rpm=payload.resp_rpm,
        bioz_ohm=payload.bioz_ohm,
        activity_level=payload.activity_level.value,
        steps_per_min=payload.steps_per_min,
        fall_detected=payload.fall_detected,
        battery_pct=payload.battery_pct,
        measured_at=payload.measured_at or now,
        received_at=now,
    )

    evaluation = evaluate_reading(user, reading, recent_readings)
    reading.status = evaluation.status.value

    db.add(reading)
    db.commit()
    db.refresh(reading)

    notification = await dispatch_alert(
        db=db,
        user=user,
        reading=reading,
        evaluation=evaluation,
        parent_reachable=payload.parent_reachable,
    )

    if notification is not None:
        db.refresh(notification)

    return TelemetryIngestResponse(
        reading=TelemetryReadingResponse.model_validate(reading),
        status=evaluation.status.value,
        reason=evaluation.reason,
        notification_id=notification.id if notification else None,
        emergency_called=notification.emergency_called if notification else False,
    )


def get_latest_telemetry(db: Session, user_id: int) -> LatestTelemetryResponse:
    """Return the latest sensor reading and unread alert count (HTTP polling fallback)."""
    get_user_or_404(db, user_id)

    latest = db.scalar(
        select(SensorReading)
        .where(SensorReading.user_id == user_id)
        .order_by(SensorReading.measured_at.desc(), SensorReading.id.desc())
        .limit(1)
    )
    unread_count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    ) or 0
    active_alert = db.scalar(
        select(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(1)
    )

    return LatestTelemetryResponse(
        user_id=user_id,
        current_status=latest.status if latest else AlertStatus.green.value,
        reading=TelemetryReadingResponse.model_validate(latest) if latest else None,
        unread_alerts_count=int(unread_count),
        active_alert=NotificationResponse.model_validate(active_alert) if active_alert else None,
    )


def get_telemetry_history(db: Session, user_id: int, hours: int = 24) -> list[TelemetryReadingResponse]:
    """Return chronological readings for the requested lookback window."""
    get_user_or_404(db, user_id)
    since = utc_now() - timedelta(hours=hours)
    stmt = (
        select(SensorReading)
        .where(
            SensorReading.user_id == user_id,
            SensorReading.measured_at >= since,
        )
        .order_by(SensorReading.measured_at.asc(), SensorReading.id.asc())
    )
    readings = db.scalars(stmt).all()
    return [TelemetryReadingResponse.model_validate(r) for r in readings]
