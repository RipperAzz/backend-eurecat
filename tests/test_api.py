"""End-to-end API, WebSocket, alert engine, 112 escalation, and report tests."""

import re
import time

from fastapi.testclient import TestClient

from app.features.alerts import notifier


def _register_user(
    client: TestClient,
    email: str,
    password: str = "secreto123",
    birth_date: str = "2008-05-10",
    name: str | None = "Marta",
    dni: str | None = None,
    diseases: list[str] | None = None,
    sports: list[str] | None = None,
) -> dict:
    payload = {
        "email": email,
        "password": password,
        "birth_date": birth_date,
        "diseases": diseases or [],
        "sports": sports or [],
    }
    if name is not None:
        payload["name"] = name
    if dni is not None:
        payload["dni"] = dni

    resp = client.post("/api/v1/users/register", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_health_check(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_user_register_login_and_multiple_parents(client: TestClient) -> None:
    child = _register_user(
        client,
        email="child@eurecat.org",
        birth_date="2012-03-15",
        name=None,
        dni="12345678a",
        diseases=["asma", "Asma"],
        sports=["running", "natacion"],
    )
    assert child["name"].startswith("Usuario-")
    assert child["dni"] == "12345678A"
    assert child["diseases"] == ["asma"]
    assert child["sports"] == ["running", "natacion"]
    assert child["age"] >= 13

    parent1 = _register_user(client, email="madre@eurecat.org", birth_date="1980-01-20", name="Ana")
    parent2 = _register_user(client, email="padre@eurecat.org", birth_date="1979-11-05", name="Carlos")

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/users/register",
        json={"email": "child@eurecat.org", "password": "password123", "birth_date": "2010-01-01"},
    )
    assert dup.status_code == 409

    # Login valid & invalid
    login_ok = client.post(
        "/api/v1/users/login",
        json={"email": "child@eurecat.org", "password": "secreto123"},
    )
    assert login_ok.status_code == 200
    assert login_ok.json()["access_token"]

    login_bad = client.post(
        "/api/v1/users/login",
        json={"email": "child@eurecat.org", "password": "wrong"},
    )
    assert login_bad.status_code == 401

    # Link two parents to the same child
    r1 = client.post(f"/api/v1/users/{parent1['id']}/children/{child['id']}")
    r2 = client.post(f"/api/v1/users/{parent2['id']}/children/{child['id']}")
    assert r1.status_code == 201
    assert r2.status_code == 201

    child_profile = client.get(f"/api/v1/users/{child['id']}").json()
    parent_emails = {p["email"] for p in child_profile["parents"]}
    assert parent_emails == {"madre@eurecat.org", "padre@eurecat.org"}

    parent1_profile = client.get(f"/api/v1/users/{parent1['id']}").json()
    assert [c["id"] for c in parent1_profile["children"]] == [child["id"]]

    # Update profile, diseases, and sports via PUT/PATCH
    patch_resp = client.patch(
        f"/api/v1/users/{child['id']}",
        json={
            "name": "MartaUpdated",
            "diseases": ["Asma", "Al·lèrgies respiratòries"],
            "sports": ["Córrer", "Pàdel"],
        },
    )
    assert patch_resp.status_code == 200
    updated_data = patch_resp.json()
    assert updated_data["name"] == "MartaUpdated"
    assert updated_data["diseases"] == ["Asma", "Al·lèrgies respiratòries"]
    assert updated_data["sports"] == ["Córrer", "Pàdel"]


def test_telemetry_states_green_amber_blue_and_sports_context(client: TestClient) -> None:
    athlete = _register_user(
        client,
        email="runner@eurecat.org",
        birth_date="2000-06-01",
        name="Marc",
        sports=["running"],
    )

    # Normal resting -> GREEN
    green_resp = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": athlete["id"],
            "temp_c": 36.6,
            "hr_bpm": 70,
            "resp_rpm": 14,
            "bioz_ohm": 490.0,
            "activity_level": "rest",
            "steps_per_min": 0,
            "fall_detected": False,
            "battery_pct": 95,
        },
    )
    assert green_resp.status_code == 201
    assert green_resp.json()["status"] == "green"
    assert green_resp.json()["notification_id"] is None

    # Elevated HR during running (high activity) -> stays GREEN
    sport_resp = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": athlete["id"],
            "temp_c": 37.2,
            "hr_bpm": 158,
            "resp_rpm": 28,
            "bioz_ohm": 510.0,
            "activity_level": "high",
            "steps_per_min": 165,
            "fall_detected": False,
            "battery_pct": 90,
        },
    )
    assert sport_resp.status_code == 201
    assert sport_resp.json()["status"] == "green"

    # Mild fever -> AMBER
    amber_resp = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": athlete["id"],
            "temp_c": 37.8,
            "hr_bpm": 92,
            "resp_rpm": 18,
            "bioz_ohm": 520.0,
            "activity_level": "rest",
            "battery_pct": 88,
        },
    )
    assert amber_resp.status_code == 201
    assert amber_resp.json()["status"] == "amber"
    assert amber_resp.json()["notification_id"] is not None

    # Dehydration -> BLUE
    blue_resp = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": athlete["id"],
            "temp_c": 37.5,
            "hr_bpm": 102,
            "resp_rpm": 20,
            "bioz_ohm": 655.0,
            "activity_level": "light",
            "battery_pct": 85,
        },
    )
    assert blue_resp.status_code == 201
    assert blue_resp.json()["status"] == "blue"

    # HTTP fallback /latest and /history
    latest = client.get(f"/api/v1/telemetry/{athlete['id']}/latest")
    assert latest.status_code == 200
    assert latest.json()["current_status"] == "blue"
    assert latest.json()["unread_alerts_count"] == 2

    history = client.get(f"/api/v1/telemetry/{athlete['id']}/history?hours=24")
    assert history.status_code == 200
    assert len(history.json()) == 4


def test_red_alert_ack_cancels_escalation_and_unreachable_parent_escalates(
    client: TestClient, monkeypatch
) -> None:
    child = _register_user(client, email="hijo@eurecat.org", birth_date="2014-07-01", name="Leo")
    parent = _register_user(client, email="tutor@eurecat.org", birth_date="1982-04-10", name="Laura")
    client.post(f"/api/v1/users/{parent['id']}/children/{child['id']}")

    monkeypatch.setattr(notifier, "ALERT_ACK_TIMEOUT_SEC", 0.25)

    # 1) RED alert acknowledged immediately -> no 112 escalation
    red_ack = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": child["id"],
            "temp_c": 37.0,
            "hr_bpm": 120,
            "resp_rpm": 22,
            "bioz_ohm": 500.0,
            "activity_level": "rest",
            "fall_detected": True,
            "parent_reachable": True,
        },
    )
    assert red_ack.status_code == 201
    notif_id = red_ack.json()["notification_id"]
    assert red_ack.json()["status"] == "red"
    assert red_ack.json()["emergency_called"] is False

    ack_resp = client.post(f"/api/v1/alerts/{notif_id}/ack")
    assert ack_resp.status_code == 200
    assert ack_resp.json()["notification"]["is_read"] is True

    time.sleep(0.35)
    alerts_after_ack = client.get(f"/api/v1/alerts/{child['id']}").json()
    assert len(alerts_after_ack) == 1
    assert alerts_after_ack[0]["emergency_called"] is False

    # 2) RED alert with parent_reachable=False -> immediate mock 112 escalation
    red_no_net = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": child["id"],
            "temp_c": 39.8,
            "hr_bpm": 150,
            "resp_rpm": 28,
            "bioz_ohm": 540.0,
            "activity_level": "rest",
            "fall_detected": False,
            "parent_reachable": False,
        },
    )
    assert red_no_net.status_code == 201
    assert red_no_net.json()["status"] == "red"
    assert red_no_net.json()["emergency_called"] is True

    alerts_after_escalation = client.get(f"/api/v1/alerts/{child['id']}").json()
    types = [a["type"] for a in alerts_after_escalation]
    assert "EMERGENCY_ESCALATED_112" in types

    # 3) RED alert with parent_reachable=True and no ACK -> escalates after timeout
    red_timeout = client.post(
        "/api/v1/telemetry/readings",
        json={
            "user_id": child["id"],
            "temp_c": 36.8,
            "hr_bpm": 155,
            "resp_rpm": 24,
            "bioz_ohm": 510.0,
            "activity_level": "rest",
            "fall_detected": False,
            "parent_reachable": True,
        },
    )
    assert red_timeout.status_code == 201
    timeout_notif_id = red_timeout.json()["notification_id"]

    time.sleep(0.45)
    alerts_after_timeout = client.get(f"/api/v1/alerts/{child['id']}").json()
    target = next(a for a in alerts_after_timeout if a["id"] == timeout_notif_id)
    assert target["emergency_called"] is True


def test_websocket_live_push_and_reports_csv_pdf(client: TestClient) -> None:
    user = _register_user(
        client,
        email="ws@eurecat.org",
        birth_date="1995-09-12",
        name="Elena",
        diseases=["hipertension"],
        sports=["ciclismo"],
    )

    with client.websocket_connect(f"/ws/{user['id']}") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"
        assert hello["user_id"] == user["id"]

        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["event"] == "pong"

        resp = client.post(
            "/api/v1/telemetry/readings",
            json={
                "user_id": user["id"],
                "temp_c": 37.5,
                "hr_bpm": 100,
                "resp_rpm": 19,
                "bioz_ohm": 650.0,
                "activity_level": "rest",
            },
        )
        assert resp.status_code == 201

        pushed = ws.receive_json()
        assert pushed["event"] == "alert"
        assert pushed["status"] == "blue"
        assert pushed["notification"]["type"] == "DEHYDRATION"

    # CSV report with mandatory DD/MM/YYYY [HH:MM:SS] datetime format
    csv_resp = client.get(f"/api/v1/reports/{user['id']}/csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    csv_lines = csv_resp.text.strip().splitlines()
    assert len(csv_lines) == 2
    assert re.match(r"^\d{2}/\d{2}/\d{4} \[\d{2}:\d{2}:\d{2}\],", csv_lines[1])

    # PDF report
    pdf_resp = client.get(f"/api/v1/reports/{user['id']}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
