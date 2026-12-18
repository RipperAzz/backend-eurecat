"""CSV and PDF report generation with mandatory DD/MM/YYYY [HH:MM:SS] formatting."""

import csv
import io

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import format_report_datetime, utc_now
from app.features.alerts.models import Notification
from app.features.telemetry.models import SensorReading
from app.features.users.models import User
from app.features.users.service import get_user_or_404


def _safe_pdf_text(text: str) -> str:
    """Normalize text to Latin-1 safe characters for built-in PDF fonts."""
    normalized = (
        text.replace("—", "-")
        .replace("–", "-")
        .replace("Ω", "Ohm")
        .replace("•", "-")
    )
    return normalized.encode("latin-1", errors="replace").decode("latin-1")


def _load_report_data(
    db: Session, user_id: int
) -> tuple[User, list[SensorReading], list[Notification]]:
    user = get_user_or_404(db, user_id)
    readings = list(
        db.scalars(
            select(SensorReading)
            .where(SensorReading.user_id == user_id)
            .order_by(SensorReading.measured_at.desc(), SensorReading.id.desc())
        ).all()
    )
    notifications = list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        ).all()
    )
    return user, readings, notifications


def generate_csv_report(db: Session, user_id: int) -> str:
    """Build a CSV string containing user telemetry readings with formatted datetimes."""
    user, readings, _ = _load_report_data(db, user_id)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "datetime",
            "user_id",
            "user_name",
            "age",
            "status",
            "temp_c",
            "hr_bpm",
            "resp_rpm",
            "bioz_ohm",
            "activity_level",
            "steps_per_min",
            "fall_detected",
            "battery_pct",
        ]
    )

    for reading in readings:
        writer.writerow(
            [
                format_report_datetime(reading.measured_at),
                user.id,
                user.name,
                user.age,
                reading.status,
                f"{reading.temp_c:.2f}",
                reading.hr_bpm,
                reading.resp_rpm,
                f"{reading.bioz_ohm:.1f}",
                reading.activity_level,
                reading.steps_per_min,
                reading.fall_detected,
                reading.battery_pct,
            ]
        )

    return buffer.getvalue()


def generate_pdf_report(db: Session, user_id: int) -> bytes:
    """Build a PDF report summarizing user profile, readings, and alerts."""
    user, readings, notifications = _load_report_data(db, user_id)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", style="B", size=15)
    pdf.cell(
        0,
        10,
        _safe_pdf_text("Informe de Salud - Wearable Reto Eurecat 24h"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", size=9)
    pdf.cell(
        0,
        6,
        _safe_pdf_text(f"Generado: {format_report_datetime(utc_now())}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(3)

    # User Summary
    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "Resumen del Usuario", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", size=10)

    diseases_str = ", ".join(user.diseases) if user.diseases else "Ninguna"
    sports_str = ", ".join(user.sports) if user.sports else "Ninguno"
    profile_lines = [
        f"Nombre: {user.name} (ID: {user.id})",
        f"Email: {user.email} | DNI: {user.dni or 'No registrado'}",
        f"Fecha de nacimiento: {user.birth_date.strftime('%d/%m/%Y')} | Edad calculada: {user.age} anos",
        f"Enfermedades: {diseases_str}",
        f"Deportes: {sports_str}",
    ]
    for line in profile_lines:
        pdf.multi_cell(0, 6, _safe_pdf_text(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(4)

    # Readings Table
    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, _safe_pdf_text(f"Lecturas de Telemetría ({len(readings)})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not readings:
        pdf.set_font("Helvetica", style="I", size=10)
        pdf.cell(0, 6, "Sin lecturas registradas.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        col_widths = [42, 18, 18, 16, 16, 20, 22, 18, 20]
        headers = ["datetime", "Estado", "Temp(C)", "FC", "FR", "BioZ", "Actividad", "Caida", "Bat(%)"]

        pdf.set_font("Helvetica", style="B", size=8)
        for width, header in zip(col_widths, headers):
            pdf.cell(width, 7, header, border=1)
        pdf.ln()

        pdf.set_font("Helvetica", size=8)
        for reading in readings[:50]:
            row = [
                format_report_datetime(reading.measured_at),
                reading.status.upper(),
                f"{reading.temp_c:.1f}",
                str(reading.hr_bpm),
                str(reading.resp_rpm),
                f"{reading.bioz_ohm:.0f}",
                reading.activity_level,
                "SI" if reading.fall_detected else "NO",
                f"{reading.battery_pct}%",
            ]
            for width, value in zip(col_widths, row):
                pdf.cell(width, 6, _safe_pdf_text(value), border=1)
            pdf.ln()

    pdf.ln(5)

    # Notifications / Alerts Section
    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, _safe_pdf_text(f"Historial de Alertas ({len(notifications)})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not notifications:
        pdf.set_font("Helvetica", style="I", size=10)
        pdf.cell(0, 6, "Sin alertas registradas.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.set_font("Helvetica", size=9)
        for alert in notifications[:30]:
            dt_str = format_report_datetime(alert.created_at)
            ack_str = "ACK" if alert.is_read else "Pendiente"
            esc_str = " | 112=SI" if alert.emergency_called else ""
            header_line = f"[{dt_str}] {alert.status.upper()} | {alert.type} ({ack_str}{esc_str})"
            pdf.set_font("Helvetica", style="B", size=9)
            pdf.multi_cell(0, 5, _safe_pdf_text(header_line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", size=9)
            pdf.multi_cell(0, 5, _safe_pdf_text(alert.content), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1)

    return bytes(pdf.output())
