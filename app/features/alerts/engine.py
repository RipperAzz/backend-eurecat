"""Contextual health-state evaluation engine (GREEN / BLUE / AMBER / RED)."""

from dataclasses import dataclass

from app.features.alerts.models import AlertStatus, NotificationType
from app.features.telemetry.models import ActivityLevel, SensorReading
from app.features.users.models import User


@dataclass(frozen=True)
class EvaluationResult:
    """Outcome of evaluating a sensor reading in the user's clinical/sport context."""

    status: AlertStatus
    notification_type: NotificationType | None
    content: str
    reason: str


def _has_respiratory_condition(diseases: list[str]) -> bool:
    keywords = ("asma", "asthma", "epoc", "copd", "bronquitis")
    return any(any(kw in disease.lower() for kw in keywords) for disease in diseases)


def _practices_endurance_sport(sports: list[str]) -> bool:
    keywords = ("running", "correr", "atletismo", "ciclismo", "cycling", "natacion", "triatlon", "futbol")
    return any(any(kw in sport.lower() for kw in keywords) for sport in sports)


def evaluate_reading(
    user: User,
    reading: SensorReading,
    recent_readings: list[SensorReading] | None = None,
) -> EvaluationResult:
    """Determine the unified traffic-light state for an incoming sensor reading."""
    recent = recent_readings or []
    age = user.age
    diseases = user.diseases or []
    sports = user.sports or []
    activity = reading.activity_level
    max_expected_hr = max(145, 220 - age)

    # 1. RED — Emergency / critical thresholds
    if reading.fall_detected:
        return EvaluationResult(
            status=AlertStatus.red,
            notification_type=NotificationType.EMERGENCY,
            content=(
                f"EMERGENCIA: Caída detectada para {user.name} "
                f"(FC {reading.hr_bpm} bpm, Temp {reading.temp_c:.1f}°C)."
            ),
            reason="Caída confirmada por acelerómetro LIS2DW12",
        )

    if reading.temp_c >= 39.5 or reading.temp_c <= 34.5:
        return EvaluationResult(
            status=AlertStatus.red,
            notification_type=NotificationType.EMERGENCY,
            content=(
                f"EMERGENCIA: Temperatura corporal crítica ({reading.temp_c:.1f}°C) "
                f"detectada en {user.name}."
            ),
            reason=f"Temperatura crítica ({reading.temp_c:.1f}°C)",
        )

    if activity == ActivityLevel.rest.value and (reading.hr_bpm > 140 or reading.hr_bpm < 40):
        return EvaluationResult(
            status=AlertStatus.red,
            notification_type=NotificationType.EMERGENCY,
            content=(
                f"EMERGENCIA: Frecuencia cardíaca crítica en reposo ({reading.hr_bpm} bpm) "
                f"para {user.name}."
            ),
            reason=f"FC crítica en reposo ({reading.hr_bpm} bpm)",
        )

    if reading.hr_bpm > max(185, int(max_expected_hr * 1.05)):
        return EvaluationResult(
            status=AlertStatus.red,
            notification_type=NotificationType.EMERGENCY,
            content=(
                f"EMERGENCIA: Frecuencia cardíaca extrema ({reading.hr_bpm} bpm) "
                f"supera el umbral seguro para edad {age}."
            ),
            reason=f"FC extrema ({reading.hr_bpm} bpm) para edad {age}",
        )

    if reading.resp_rpm >= 35 or reading.resp_rpm <= 6:
        return EvaluationResult(
            status=AlertStatus.red,
            notification_type=NotificationType.EMERGENCY,
            content=(
                f"EMERGENCIA: Frecuencia respiratoria crítica ({reading.resp_rpm} rpm) "
                f"en {user.name}."
            ),
            reason=f"FR crítica ({reading.resp_rpm} rpm)",
        )

    # 2. BLUE — Dehydration pattern (elevated bioimpedance + thermal/HR drift)
    avg_bioz = sum(r.bioz_ohm for r in recent) / len(recent) if recent else reading.bioz_ohm
    avg_hr = sum(r.hr_bpm for r in recent) / len(recent) if recent else reading.hr_bpm
    bioz_rising = len(recent) >= 2 and (reading.bioz_ohm - avg_bioz) >= 35.0 and reading.bioz_ohm >= 560.0
    hr_drift = (
        (activity in {ActivityLevel.rest.value, ActivityLevel.light.value} and reading.hr_bpm >= 95)
        or (len(recent) >= 2 and (reading.hr_bpm - avg_hr) >= 12.0)
    )

    if (
        (reading.bioz_ohm >= 620.0 or bioz_rising)
        and hr_drift
        and reading.temp_c >= 37.3
    ) or (reading.bioz_ohm >= 680.0 and (reading.temp_c >= 37.1 or reading.hr_bpm >= 90)):
        return EvaluationResult(
            status=AlertStatus.blue,
            notification_type=NotificationType.DEHYDRATION,
            content=(
                f"AVISO DESHIDRATACIÓN: Bioimpedancia elevada ({reading.bioz_ohm:.0f} Ohm), "
                f"FC {reading.hr_bpm} bpm y Temp {reading.temp_c:.1f}°C. Se recomienda hidratación."
            ),
            reason="Patrón compatible con deshidratación (BioZ elevada + deriva térmica/pulso)",
        )

    # 3. AMBER — Mild warning (contextualized with sports and chronic conditions)
    is_exercising = activity in {ActivityLevel.moderate.value, ActivityLevel.high.value}
    athletic = _practices_endurance_sport(sports)
    has_respiratory = _has_respiratory_condition(diseases)

    if reading.temp_c >= 37.6 or reading.temp_c <= 35.4:
        return EvaluationResult(
            status=AlertStatus.amber,
            notification_type=NotificationType.WARNING,
            content=(
                f"PRECAUCIÓN: Temperatura fuera de rango habitual ({reading.temp_c:.1f}°C) "
                f"en {user.name}."
            ),
            reason=f"Variación térmica leve ({reading.temp_c:.1f}°C)",
        )

    if activity == ActivityLevel.rest.value and reading.hr_bpm > 105:
        return EvaluationResult(
            status=AlertStatus.amber,
            notification_type=NotificationType.WARNING,
            content=(
                f"PRECAUCIÓN: Pulso elevado en reposo ({reading.hr_bpm} bpm) para {user.name}."
            ),
            reason=f"Taquicardia leve en reposo ({reading.hr_bpm} bpm)",
        )

    if is_exercising and not athletic and reading.hr_bpm > int(max_expected_hr * 0.92):
        return EvaluationResult(
            status=AlertStatus.amber,
            notification_type=NotificationType.WARNING,
            content=(
                f"PRECAUCIÓN: Esfuerzo cardiovascular alto ({reading.hr_bpm} bpm) durante actividad {activity}."
            ),
            reason="FC cercana al máximo teórico durante ejercicio",
        )

    resp_amber_threshold = 22 if has_respiratory else 24
    if activity == ActivityLevel.rest.value and reading.resp_rpm >= resp_amber_threshold:
        return EvaluationResult(
            status=AlertStatus.amber,
            notification_type=NotificationType.WARNING,
            content=(
                f"PRECAUCIÓN: Frecuencia respiratoria elevada en reposo ({reading.resp_rpm} rpm) "
                f"en {user.name}."
            ),
            reason=f"FR elevada en reposo ({reading.resp_rpm} rpm)",
        )

    if reading.bioz_ohm >= 600.0:
        return EvaluationResult(
            status=AlertStatus.amber,
            notification_type=NotificationType.WARNING,
            content=(
                f"PRECAUCIÓN: Bioimpedancia en límite alto ({reading.bioz_ohm:.0f} Ohm). "
                "Vigilar hidratación."
            ),
            reason=f"Bioimpedancia en umbral preventivo ({reading.bioz_ohm:.0f} Ohm)",
        )

    if reading.battery_pct <= 15:
        return EvaluationResult(
            status=AlertStatus.amber,
            notification_type=NotificationType.WARNING,
            content=f"AVISO BATERÍA: La pulsera de {user.name} tiene {reading.battery_pct}% de batería.",
            reason=f"Batería baja ({reading.battery_pct}%)",
        )

    # 4. GREEN — Normal baseline
    return EvaluationResult(
        status=AlertStatus.green,
        notification_type=None,
        content="Parámetros normales.",
        reason="Parámetros dentro de la línea base habitual",
    )
