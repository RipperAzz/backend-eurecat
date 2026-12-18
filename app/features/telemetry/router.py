"""REST endpoints for wearable telemetry ingestion, latest status, and history."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.features.telemetry import service
from app.features.telemetry.schemas import (
    LatestTelemetryResponse,
    TelemetryIngestResponse,
    TelemetryReadingCreate,
    TelemetryReadingResponse,
)

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/readings", response_model=TelemetryIngestResponse, status_code=status.HTTP_201_CREATED)
async def create_reading(
    payload: TelemetryReadingCreate,
    db: Session = Depends(get_db),
) -> TelemetryIngestResponse:
    """Ingest a bracelet sensor reading, evaluate state, and trigger live alerts."""
    return await service.ingest_reading(db, payload)


@router.get("/{user_id}/latest", response_model=LatestTelemetryResponse)
def get_latest(user_id: int, db: Session = Depends(get_db)) -> LatestTelemetryResponse:
    """HTTP fallback returning the latest reading and current health status."""
    return service.get_latest_telemetry(db, user_id)


@router.get("/{user_id}/history", response_model=list[TelemetryReadingResponse])
def get_history(
    user_id: int,
    hours: int = Query(default=24, ge=1, le=720),
    db: Session = Depends(get_db),
) -> list[TelemetryReadingResponse]:
    """Return telemetry history over the last N hours for trend charts."""
    return service.get_telemetry_history(db, user_id, hours=hours)
