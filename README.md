# Backend — Wearable de Salud (Repte Eurecat 24h)

Prototip funcional **FastAPI + SQLAlchemy 2.0 + SQLite + WebSockets** disenyat per conectarse amb l'app Flutter.

## Arranque rápido

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Documentació interactiva disponible en:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Variables de entorn especials.

- `DATABASE_URL` (per defecte `sqlite:///./wearable.db`)
- `ALERT_ACK_TIMEOUT_SEC` (per defecte `10.0` segons avans de -> 112 simulado)
- `SECRET_KEY` (clau HMAC per tokens de prototip)
- `CORS_ORIGINS` (per defecte`*`)

## Endpoints principales

- **Usuarios (`/api/v1/users`)**: `POST /register`, `POST /login`, `GET /{user_id}`, `POST /{user_id}/children/{child_id}`
- **Telemetría (`/api/v1/telemetry`)**: `POST /readings`, `GET /{user_id}/latest`, `GET /{user_id}/history?hours=24`
- **Alertes (`/api/v1/alerts`)**: `GET /{user_id}`, `POST /{notification_id}/ack`
- **Informes (`/api/v1/reports`)**: `GET /{user_id}/csv`, `GET /{user_id}/pdf` (dates en format `DD/MM/YYYY [HH:MM:SS]`)
- **Temps real**: `WS /ws/{user_id}`

## Simulador i tests

```bash
# Ejecutar suite de tests
pytest -v

# Simular secuencia green -> amber -> blue -> red para el usuario 1
python simulate_wearable.py --user-id 1 --scenario sequence
```
