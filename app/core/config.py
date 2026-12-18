"""Application configuration and formatting helpers."""

import os
from datetime import datetime, timezone

APP_NAME: str = "Wearable Salud API — Reto Eurecat 24h"
APP_VERSION: str = "0.1.0"
API_V1_PREFIX: str = "/api/v1"

DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./wearable.db")
ALERT_ACK_TIMEOUT_SEC: float = float(os.getenv("ALERT_ACK_TIMEOUT_SEC", "10.0"))
SECRET_KEY: str = os.getenv("SECRET_KEY", "eurecat-24h-prototype-secret-key")
CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

REPORT_DATETIME_FORMAT: str = "%d/%m/%Y [%H:%M:%S]"


def utc_now() -> datetime:
    """Return a naive UTC datetime for consistent SQLite persistence."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def format_report_datetime(dt: datetime | None) -> str:
    """Format a datetime using the mandatory DD/MM/YYYY [HH:MM:SS] format."""
    if dt is None:
        return ""
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.strftime(REPORT_DATETIME_FORMAT)
