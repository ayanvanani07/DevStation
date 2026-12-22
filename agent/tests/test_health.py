"""Tests for FastAPI health, version, root, and WebSocket endpoints."""


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "DevStation Agent"
    assert payload["api_prefix"] == "/api/v1"
    assert payload["ws_events"] == "/ws/v1/events"


def test_health_endpoint(client, isolated_env):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()

    assert payload["status"] == "healthy"
    assert payload["service"] == "DevStation Agent"
    assert payload["version"] == "1.0.0-rc.1"
    assert isinstance(payload["pid"], int)
    assert payload["database"]["connected"] is True
    assert payload["database"]["dialect"] == "sqlite"
    assert payload["database"]["path"] == str(isolated_env.resolve())
    assert "cpu_percent" in payload["system"]
    assert "memory_percent" in payload["system"]


def test_version_endpoint(client):
    response = client.get("/api/v1/version")
    assert response.status_code == 200
    payload = response.json()

    assert payload["name"] == "DevStation Agent"
    assert payload["version"] == "1.0.0-rc.1"
    assert payload["api_prefix"] == "/api/v1"
    assert payload["ws_prefix"] == "/ws/v1"
    assert payload["python_version"]


def test_websocket_events_handshake_and_ping(client):
    with client.websocket_connect("/ws/v1/events") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "agent.connected"
        assert hello["version"] == "1.0.0-rc.1"

        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["type"] == "pong"
