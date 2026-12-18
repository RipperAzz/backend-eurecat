"""FastAPI application entrypoint, lifespan management, routers, and WebSocket endpoint."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import API_V1_PREFIX, APP_NAME, APP_VERSION, CORS_ORIGINS
from app.core.database import Base, engine
from app.core.websocket_manager import ws_manager
from app.features.alerts.models import Notification  # noqa: F401
from app.features.alerts.notifier import cancel_all_pending_escalations
from app.features.alerts.router import router as alerts_router
from app.features.reports.router import router as reports_router
from app.features.telemetry.models import SensorReading  # noqa: F401
from app.features.telemetry.router import router as telemetry_router
from app.features.users.models import User, UserRelation  # noqa: F401
from app.features.users.router import router as users_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables on startup and clean up pending tasks on shutdown."""
    Base.metadata.create_all(bind=engine)
    yield
    await cancel_all_pending_escalations()


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users_router, prefix=API_V1_PREFIX)
app.include_router(telemetry_router, prefix=API_V1_PREFIX)
app.include_router(alerts_router, prefix=API_V1_PREFIX)
app.include_router(reports_router, prefix=API_V1_PREFIX)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}


@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: int) -> None:
    """Real-time bidirectional WebSocket channel for telemetry states and alerts."""
    await ws_manager.connect(user_id, websocket)
    try:
        await websocket.send_json({"event": "connected", "user_id": user_id})
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"event": "pong", "user_id": user_id})
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
    except Exception:
        ws_manager.disconnect(user_id, websocket)
