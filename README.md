# Backend — Wearable de Salud (Reto Eurecat 24h)

Prototipo funcional en **FastAPI + SQLAlchemy 2.0 + SQLite + WebSockets** diseñado para conectarse directamente con la aplicación Flutter del reto Eurecat 24h.

## Arranque rápido

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Documentación interactiva disponible en:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Variables de entorno opcionales

- `DATABASE_URL` (por defecto `sqlite:///./wearable.db`)
- `ALERT_ACK_TIMEOUT_SEC` (por defecto `10.0` segundos antes de escalar al 112 simulado)
- `SECRET_KEY` (clave HMAC para tokens de prototipo)
- `CORS_ORIGINS` (por defecto `*`)

## Endpoints principales

- **Usuarios (`/api/v1/users`)**: `POST /register`, `POST /login`, `GET /{user_id}`, `POST /{user_id}/children/{child_id}`
- **Telemetría (`/api/v1/telemetry`)**: `POST /readings`, `GET /{user_id}/latest`, `GET /{user_id}/history?hours=24`
- **Alertas (`/api/v1/alerts`)**: `GET /{user_id}`, `POST /{notification_id}/ack`
- **Informes (`/api/v1/reports`)**: `GET /{user_id}/csv`, `GET /{user_id}/pdf` (fechas en formato `DD/MM/YYYY [HH:MM:SS]`)
- **Tiempo real**: `WS /ws/{user_id}`

## Simulador de pulsera y tests

```bash
# Ejecutar suite de tests
pytest -v

# Simular secuencia green -> amber -> blue -> red para el usuario 1
python simulate_wearable.py --user-id 1 --scenario sequence
```
