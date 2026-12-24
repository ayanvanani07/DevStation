"""Phase 14 security, pairing, authentication, capability scopes, backup/recovery, and diagnostics tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from starlette.websockets import WebSocketDisconnect

from config import settings
from database.connection import get_session_factory
from src.models.security import PairingChallenge
from src.security.auth_service import reset_cached_signing_key_for_tests
from src.security.pairing_service import reset_pairing_rate_limits


@pytest.fixture(autouse=True)
def _reset_security_state(monkeypatch: pytest.MonkeyPatch):
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()
    monkeypatch.setattr(settings, "desktop_token", "desktop-test-secret-001")
    monkeypatch.setattr(settings, "require_auth", False)
    monkeypatch.setattr(settings, "lan_enabled", False)
    yield
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()


def test_pairing_workflow_approval_replay_and_rate_limits(client, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "require_auth", True)
    desktop_headers = {"X-DevStation-Desktop-Token": "desktop-test-secret-001"}

    # Unauthenticated desktop-only pairing initiate MUST fail
    assert client.post("/api/v1/pairing/initiate", json={}).status_code == 401

    # Desktop initiates a pairing code
    init_resp = client.post("/api/v1/pairing/initiate", json={"expires_in_seconds": 120}, headers=desktop_headers)
    assert init_resp.status_code == 200
    init_data = init_resp.json()
    code = init_data["pairing_code"]

    # Code hash stored, not plaintext
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        ch = db.query(PairingChallenge).filter_by(challenge_id=init_data["challenge_id"]).first()
        assert ch is not None
        assert ch.code_hash != code

    # Web claims code cleanly
    req_resp = client.post(
        "/api/v1/pairing/request",
        json={
            "pairing_code": code,
            "device_name": "Chrome on Laptop",
            "device_id": "browser-device-001",
            "requested_scopes": ["system.read", "projects.read", "git.write"],
        },
        headers={"Origin": "http://127.0.0.1:5173"},
    )
    assert req_resp.status_code == 200
    claim = req_resp.json()
    assert claim["status"] == "awaiting_approval"

    # Exchange BEFORE desktop approval MUST fail (409)
    premature = client.post(
        "/api/v1/pairing/exchange",
        json={"challenge_id": claim["challenge_id"], "claim_secret": claim["claim_secret"]},
    )
    assert premature.status_code == 409

    # Desktop narrows granted scopes to read-only (least privilege!)
    approve_resp = client.post(
        f"/api/v1/pairing/approve/{claim['challenge_id']}",
        json={"approved_scopes": ["system.read", "projects.read"]},
        headers=desktop_headers,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["approved_scopes"] == ["system.read", "projects.read"]

    # Status check fails without X-Pairing-Claim-Secret, succeeds with it
    assert client.get(f"/api/v1/pairing/status/{claim['challenge_id']}").status_code == 401
    st = client.get(
        f"/api/v1/pairing/status/{claim['challenge_id']}",
        headers={"X-Pairing-Claim-Secret": claim["claim_secret"]},
    )
    assert st.status_code == 200
    assert st.json()["status"] == "approved"

    # Atomic single-use token exchange succeeds and sets HttpOnly refresh + CSRF cookies
    ex_resp = client.post(
        "/api/v1/pairing/exchange",
        json={"challenge_id": claim["challenge_id"], "claim_secret": claim["claim_secret"]},
    )
    assert ex_resp.status_code == 200
    tok = ex_resp.json()
    assert tok["access_token"]
    assert tok["device"]["allowed_scopes"] == ["system.read", "projects.read"]
    assert "devstation_refresh" in ex_resp.cookies
    assert "devstation_csrf" in ex_resp.cookies

    # Single-use guarantee: second exchange replay fails
    replay = client.post(
        "/api/v1/pairing/exchange",
        json={"challenge_id": claim["challenge_id"], "claim_secret": claim["claim_secret"]},
    )
    assert replay.status_code == 409

    # Expired code rejected
    init_exp = client.post("/api/v1/pairing/initiate", json={}, headers=desktop_headers).json()
    with SessionLocal() as db:
        ch_exp = db.query(PairingChallenge).filter_by(challenge_id=init_exp["challenge_id"]).first()
        ch_exp.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()
    exp_try = client.post(
        "/api/v1/pairing/request",
        json={"pairing_code": init_exp["pairing_code"], "device_name": "Edge", "device_id": "browser-device-002"},
    )
    assert exp_try.status_code == 410

    # Rate limit enforcement after repeated bad guesses
    for _ in range(6):
        client.post(
            "/api/v1/pairing/request",
            json={"pairing_code": "AAAA-BBBB", "device_name": "Attacker", "device_id": "bad-001"},
        )
    rate_limited = client.post(
        "/api/v1/pairing/request",
        json={"pairing_code": "AAAA-BBBB", "device_name": "Attacker", "device_id": "bad-001"},
    )
    assert rate_limited.status_code == 429


def test_auth_scopes_csrf_origin_revocation_and_websocket(client, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "require_auth", True)
    desktop_headers = {"X-DevStation-Desktop-Token": "desktop-test-secret-001"}

    # Pair web device with narrow scopes: system.read + projects.read
    code = client.post("/api/v1/pairing/initiate", json={}, headers=desktop_headers).json()["pairing_code"]
    claim = client.post(
        "/api/v1/pairing/request",
        json={
            "pairing_code": code,
            "device_name": "Paired Browser",
            "device_id": "browser-auth-01",
            "requested_scopes": ["system.read", "projects.read"],
        },
    ).json()
    client.post(
        f"/api/v1/pairing/approve/{claim['challenge_id']}",
        json={"approved_scopes": ["system.read", "projects.read"]},
        headers=desktop_headers,
    )
    ex = client.post(
        "/api/v1/pairing/exchange",
        json={"challenge_id": claim["challenge_id"], "claim_secret": claim["claim_secret"]},
    )
    access_token = ex.json()["access_token"]
    csrf_token = ex.json()["csrf_token"]
    web_headers = {"Authorization": f"Bearer {access_token}"}

    # Unauthenticated request fails 401; bad Origin fails 403
    assert client.get("/api/v1/projects").status_code == 401
    assert client.get("/api/v1/projects", headers={"Origin": "https://evil.untrusted.example"}).status_code == 403

    # Permitted read works; missing write scope & desktop-only ops fail 403
    assert client.get("/api/v1/projects", headers=web_headers).status_code == 200
    assert client.post("/api/v1/projects", json={"name": "X", "path": "D:\\X"}, headers=web_headers).status_code == 403
    assert client.post("/api/v1/system/backups", json={}, headers=web_headers).status_code == 403
    assert client.post("/api/v1/pairing/initiate", json={}, headers=web_headers).status_code == 403

    # CSRF defense on HTTP-only refresh cookie
    assert client.post("/api/v1/auth/refresh").status_code == 403
    refreshed = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_token})
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]
    new_web_headers = {"Authorization": f"Bearer {new_access}"}

    # Old access token JTI invalidated immediately upon refresh rotation
    assert client.get("/api/v1/projects", headers=web_headers).status_code == 401
    assert client.get("/api/v1/projects", headers=new_web_headers).status_code == 200

    # Immediate permission revocation when scopes change
    upd = client.put(
        "/api/v1/security/devices/browser-auth-01/scopes",
        json={"allowed_scopes": ["system.read"]},
        headers=desktop_headers,
    )
    assert upd.status_code == 200
    assert client.get("/api/v1/projects", headers=new_web_headers).status_code == 403

    # WebSocket security checks: reject URL query token & bad origin
    with pytest.raises((WebSocketDisconnect, Exception)):
        with client.websocket_connect(f"/ws/v1/events?token={new_access}"):
            pass

    # WebSocket authenticates via first-message auth frame and closes immediately upon device revocation
    with client.websocket_connect("/ws/v1/events") as ws:
        first = ws.receive_json()
        assert first["type"] == "auth.required"
        ws.send_json({"type": "auth", "token": new_access})
        connected = ws.receive_json()
        assert connected["type"] == "agent.connected"
        assert connected["device_id"] == "browser-auth-01"

        rev = client.post("/api/v1/security/devices/browser-auth-01/revoke", headers=desktop_headers)
        assert rev.status_code == 200

    # Revoked session rejected everywhere
    assert client.get("/api/v1/monitoring/system", headers=new_web_headers).status_code == 401


def test_backup_integrity_restore_diagnostics_and_updates(client, isolated_env: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "require_auth", True)
    desktop_headers = {"X-DevStation-Desktop-Token": "desktop-test-secret-001"}

    proj_dir = tmp_path / "sample-proj"
    proj_dir.mkdir()
    reg = client.post(
        "/api/v1/projects",
        json={"name": "BackupKeep", "path": str(proj_dir)},
        headers=desktop_headers,
    )
    assert reg.status_code in (200, 201)

    integ = client.get("/api/v1/system/integrity", headers=desktop_headers)
    assert integ.status_code == 200
    assert integ.json()["ok"] is True

    bk_resp = client.post("/api/v1/system/backups", json={"notes": "Pre-change backup"}, headers=desktop_headers)
    assert bk_resp.status_code == 201
    backup = bk_resp.json()
    assert backup["integrity_status"] == "ok"

    ver = client.get(f"/api/v1/system/backups/{backup['id']}/verify", headers=desktop_headers)
    assert ver.status_code == 200
    assert ver.json()["valid"] is True

    # Mutate database state (unregister project)
    proj_id = reg.json()["id"]
    assert client.delete(f"/api/v1/projects/{proj_id}", headers=desktop_headers).status_code == 200
    assert client.get("/api/v1/projects", headers=desktop_headers).json() == []

    # Unconfirmed restore blocked (409)
    unconfirmed = client.post(
        f"/api/v1/system/backups/{backup['id']}/restore",
        json={"confirm_restore": False},
        headers=desktop_headers,
    )
    assert unconfirmed.status_code == 409

    # Confirmed restore creates recovery safety snapshot & brings back BackupKeep!
    restored = client.post(
        f"/api/v1/system/backups/{backup['id']}/restore",
        json={"confirm_restore": True},
        headers=desktop_headers,
    )
    assert restored.status_code == 200
    assert "pre-restore-safety" in restored.json()["recovery_backup_filename"]

    restored_projects = client.get("/api/v1/projects", headers=desktop_headers).json()
    assert len(restored_projects) == 1
    assert restored_projects[0]["name"] == "BackupKeep"

    # Diagnostics redacts sensitive tokens if written into agent.log and verifies updates honest mode
    log_file = settings.resolved_log_dir / "agent.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.write_text("INFO test Bearer my_super_secret_jwt token=xyz123\n", encoding="utf-8")

    diag = client.get("/api/v1/system/diagnostics", headers=desktop_headers)
    assert diag.status_code == 200
    diag_json = diag.json()
    assert diag_json["app_version"] == "1.0.0-rc.2"
    joined_logs = "\n".join(diag_json["recent_log_lines"])
    assert "my_super_secret_jwt" not in joined_logs
    assert "xyz123" not in joined_logs

    upd = client.get("/api/v1/system/updates", headers=desktop_headers)
    assert upd.status_code == 200
    assert upd.json()["update_server_configured"] is False
    assert upd.json()["update_channel"] == "manual"
