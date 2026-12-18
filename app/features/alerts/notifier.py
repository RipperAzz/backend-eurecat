"""Alert dispatching over WebSocket, simulated push notifications, and mock 112 escalation."""

import asyncio
import logging
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import ALERT_ACK_TIMEOUT_SEC, format_report_datetime
from app.core.websocket_manager import ws_manager
from app.features.alerts.engine import EvaluationResult
from app.features.alerts.models import AlertStatus, Notification, NotificationType
from app.features.telemetry.models import SensorReading
from app.features.users.models import User
from app.features.users.service import get_parent_ids

logger = logging.getLogger(__name__)

_pending_escalations: dict[int, asyncio.Task[None]] = {}


def send_push_mock(user_id: int, title: str, body: str) -> None:
    """Simulate a mobile push notification (e.g. FCM) in server logs."""
    logger.warning("[PUSH MOCK] to user_id=%s | %s: %s", user_id, title, body)


def mock_call_emergency_services(user: User, reading: SensorReading, notification_id: int) -> None:
    """Simulate notifying emergency services (112) when tutors fail to ACK in time."""
    logger.critical(
        "[112 MOCK] EMERGENCY_ESCALATED notification_id=%s user_id=%s (%s, edad=%s) "
        "temp=%.1fC hr=%sbpm resp=%srpm fall=%s at %s",
        notification_id,
        user.id,
        user.name,
        user.age,
        reading.temp_c,
        reading.hr_bpm,
        reading.resp_rpm,
        reading.fall_detected,
        format_report_datetime(reading.measured_at),
    )


def cancel_escalation_task(notification_id: int) -> None:
    """Cancel a pending 112 escalation timer when a notification is acknowledged."""
    task = _pending_escalations.pop(notification_id, None)
    if task is not None and not task.done():
        task.cancel()


async def cancel_all_pending_escalations() -> None:
    """Cancel all active escalation tasks on application shutdown."""
    tasks = list(_pending_escalations.values())
    _pending_escalations.clear()
    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


def _build_ws_payload(
    event: str,
    user_id: int,
    reading: SensorReading,
    status: str,
    reason: str,
    notification: Notification | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "event": event,
        "user_id": user_id,
        "status": status,
        "reason": reason,
        "reading": {
            "id": reading.id,
            "temp_c": reading.temp_c,
            "hr_bpm": reading.hr_bpm,
            "resp_rpm": reading.resp_rpm,
            "bioz_ohm": reading.bioz_ohm,
            "activity_level": reading.activity_level,
            "steps_per_min": reading.steps_per_min,
            "fall_detected": reading.fall_detected,
            "battery_pct": reading.battery_pct,
            "measured_at": format_report_datetime(reading.measured_at),
        },
    }
    if notification is not None:
        payload["notification"] = {
            "id": notification.id,
            "type": notification.type,
            "status": notification.status,
            "content": notification.content,
            "is_read": notification.is_read,
            "parent_notified": notification.parent_notified,
            "emergency_called": notification.emergency_called,
            "created_at": format_report_datetime(notification.created_at),
        }
    return payload


async def _escalate_to_112(
    db: Session,
    user: User,
    reading: SensorReading,
    origin_notification: Notification,
    parent_ids: list[int],
) -> Notification:
    """Mark emergency_called=True, log mock 112 call, persist escalation record, and notify WS."""
    origin_notification.emergency_called = True
    mock_call_emergency_services(user, reading, origin_notification.id)

    escalated = Notification(
        user_id=user.id,
        status=AlertStatus.red.value,
        type=NotificationType.EMERGENCY_ESCALATED_112.value,
        content=(
            "Sin respuesta de los tutores. Aviso simulado enviado a servicios de emergencia (112) "
            f"con últimos parámetros de {user.name} "
            f"(FC {reading.hr_bpm} bpm, Temp {reading.temp_c:.1f}°C, Caída={reading.fall_detected})."
        ),
        is_read=False,
        parent_notified=bool(parent_ids),
        emergency_called=True,
    )
    db.add(escalated)
    db.commit()
    db.refresh(escalated)

    ws_payload = _build_ws_payload(
        event="emergency_escalated_112",
        user_id=user.id,
        reading=reading,
        status=AlertStatus.red.value,
        reason="Escalado simulado a servicios de emergencia (112)",
        notification=escalated,
    )
    recipients = [user.id, *parent_ids]
    await ws_manager.send_to_users(recipients, ws_payload)
    send_push_mock(user.id, "112 Activado (Simulado)", escalated.content)
    return escalated


async def _delayed_112_escalation(
    notification_id: int,
    user_id: int,
    reading_id: int,
    parent_ids: list[int],
    session_factory: sessionmaker[Session],
    timeout_sec: float,
) -> None:
    """Wait for ACK timeout; if still unread, trigger simulated 112 escalation."""
    try:
        await asyncio.sleep(timeout_sec)
        with session_factory() as db:
            notification = db.get(Notification, notification_id)
            user = db.get(User, user_id)
            reading = db.get(SensorReading, reading_id)
            if notification is None or user is None or reading is None:
                return
            if notification.is_read or notification.emergency_called:
                return
            await _escalate_to_112(db, user, reading, notification, parent_ids)
    except asyncio.CancelledError:
        logger.info("112 escalation cancelled for notification_id=%s (ACK received)", notification_id)
    finally:
        _pending_escalations.pop(notification_id, None)


async def dispatch_alert(
    db: Session,
    user: User,
    reading: SensorReading,
    evaluation: EvaluationResult,
    parent_reachable: bool = True,
) -> Notification | None:
    """Persist notifications (for non-green states), push WS updates, and schedule 112 escalation."""
    if evaluation.status == AlertStatus.green or evaluation.notification_type is None:
        await ws_manager.send_to_user(
            user.id,
            _build_ws_payload(
                event="telemetry_update",
                user_id=user.id,
                reading=reading,
                status=evaluation.status.value,
                reason=evaluation.reason,
            ),
        )
        return None

    parent_ids = get_parent_ids(db, user.id)
    is_red = evaluation.status == AlertStatus.red
    parent_notified = bool(parent_ids) and parent_reachable

    notification = Notification(
        user_id=user.id,
        status=evaluation.status.value,
        type=evaluation.notification_type.value,
        content=evaluation.content,
        is_read=False,
        parent_notified=parent_notified,
        emergency_called=False,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)

    ws_payload = _build_ws_payload(
        event="alert",
        user_id=user.id,
        reading=reading,
        status=evaluation.status.value,
        reason=evaluation.reason,
        notification=notification,
    )

    recipients = [user.id]
    if parent_notified and evaluation.status in {AlertStatus.red, AlertStatus.blue}:
        recipients.extend(parent_ids)

    await ws_manager.send_to_users(recipients, ws_payload)
    for recipient_id in dict.fromkeys(recipients):
        send_push_mock(recipient_id, f"Alerta {evaluation.status.value.upper()}", evaluation.content)

    if is_red:
        if not parent_reachable:
            await _escalate_to_112(db, user, reading, notification, parent_ids)
        else:
            session_factory = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=db.get_bind(),
                expire_on_commit=False,
            )
            task = asyncio.create_task(
                _delayed_112_escalation(
                    notification_id=notification.id,
                    user_id=user.id,
                    reading_id=reading.id,
                    parent_ids=parent_ids,
                    session_factory=session_factory,
                    timeout_sec=ALERT_ACK_TIMEOUT_SEC,
                )
            )
            _pending_escalations[notification.id] = task

    return notification
