"""REST endpoints for exporting user health reports as CSV and PDF."""

import io

from fastapi import APIRouter, Depends
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.features.reports import service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{user_id}/csv")
def export_csv(user_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    """Download telemetry report as CSV with DD/MM/YYYY [HH:MM:SS] timestamps."""
    csv_content = service.generate_csv_report(db, user_id)
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="reporte_{user_id}.csv"'},
    )


@router.get("/{user_id}/pdf")
def export_pdf(user_id: int, db: Session = Depends(get_db)) -> Response:
    """Download health summary, readings table, and alerts as PDF."""
    pdf_bytes = service.generate_pdf_report(db, user_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="reporte_{user_id}.pdf"'},
    )
