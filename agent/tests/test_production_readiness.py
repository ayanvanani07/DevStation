"""Production readiness tests: config validation, persistent/live CORS, log redaction, and pre-migration backups."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from config import Settings, settings
from database.connection import configure_database, init_database
from main import create_app
from src.core.logging import SensitiveDataFilter
from src.security.auth_service import reset_cached_signing_key_for_tests
from src.security.pairing_service import reset_pairing_rate_limits


@pytest.fixture(autouse=True)
def _reset_env(monkeypatch: pytest.MonkeyPatch):
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()
    monkeypatch.setattr(settings, "desktop_token", "prod-desktop-token-001")
    monkeypatch.setattr(settings, "require_auth", False)
    monkeypatch.setattr(settings, "lan_enabled", False)
    monkeypatch.setattr(
        settings,
        "allowed_web_origins",
        [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
    )
    yield
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()


def test_startup_config_validation_rejects_unsafe_configs(tmp_path: Path):
    # Invalid environment name
    bad_env = Settings(env="invalid-env", data_dir=tmp_path)
    with pytest.raises(ValueError, match="Invalid DEVSTATION_ENV"):
        bad_env.validate_startup_config()

    # Wildcard CORS origin rejected
    bad_cors = Settings(allowed_web_origins=["*"], data_dir=tmp_path)
    with pytest.raises(ValueError, match="Wildcard"):
        bad_cors.validate_startup_config()

    # Non-HTTPS update manifest URL rejected
    bad_update = Settings(update_manifest_url="http://insecure.example/latest.json", data_dir=tmp_path)
    with pytest.raises(ValueError, match="https://"):
        bad_update.validate_startup_config()

    # Non-loopback production binding without require_auth rejected
    unsafe_prod = Settings(env="production", host="0.0.0.0", require_auth=False, data_dir=tmp_path)
    with pytest.raises(ValueError, match="DEVSTATION_REQUIRE_AUTH=true"):
        unsafe_prod.validate_startup_config()

    # Valid production config passes
    valid_prod = Settings(
        env="production",
        host="127.0.0.1",
        require_auth=True,
        allowed_web_origins=["https://devstation.example.com"],
        data_dir=tmp_path,
    )
    valid_prod.validate_startup_config()


def test_live_cors_and_persisted_network_policy_across_restart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / ".devstation" / "devstation.db"
    log_dir = tmp_path / "logs"
    monkeypatch.setattr(settings, "data_dir", db_file.parent)
    monkeypatch.setattr(settings, "db_path", db_file)
    monkeypatch.setattr(settings, "log_dir", log_dir)
    configure_database(f"sqlite:///{db_file.as_posix()}")

    d_hdrs = {"X-DevStation-Desktop-Token": "prod-desktop-token-001"}

    # First agent lifecycle: origin not yet allowed, then added dynamically
    with TestClient(create_app()) as c1:
        denied_pre = c1.options(
            "/api/v1/health",
            headers={"Origin": "https://web.devstation.example"},
        )
        assert denied_pre.status_code == 403
        assert "access-control-allow-origin" not in denied_pre.headers

        upd = c1.put(
            "/api/v1/security/network",
            json={
                "lan_enabled": True,
                "require_auth": True,
                "allowed_web_origins": ["https://web.devstation.example"],
            },
            headers=d_hdrs,
        )
        assert upd.status_code == 200
        assert "https://web.devstation.example" in upd.json()["allowed_web_origins"]

        # Live CORS preflight succeeds immediately WITHOUT restarting the agent
        allowed_pre = c1.options(
            "/api/v1/health",
            headers={"Origin": "https://web.devstation.example"},
        )
        assert allowed_pre.status_code == 204
        assert allowed_pre.headers.get("access-control-allow-origin") == "https://web.devstation.example"

    # Simulate restart with fresh in-memory settings defaults; persisted DB policy restores automatically
    monkeypatch.setattr(settings, "lan_enabled", False)
    monkeypatch.setattr(settings, "require_auth", False)
    monkeypatch.setattr(settings, "allowed_web_origins", ["http://127.0.0.1:5173"])

    with TestClient(create_app()) as c2:
        net = c2.get("/api/v1/security/network", headers=d_hdrs)
        assert net.status_code == 200
        body = net.json()
        assert body["lan_enabled"] is True
        assert body["require_auth"] is True
        assert "https://web.devstation.example" in body["allowed_web_origins"]


def test_sensitive_log_filter_redacts_args_bearer_and_uris():
    flt = SensitiveDataFilter()
    rec = logging.LogRecord(
        name="devstation.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Failed handshake header=%s uri=%s token=%s",
        args=("Bearer eyJhbGciOiJIUzI1NiJ9.secret", "postgresql://admin:s3cr3t@db.local:5432/app", "tok_999"),
        exc_info=None,
    )
    assert flt.filter(rec) is True
    rendered = rec.getMessage()
    assert "eyJhbGciOiJIUzI1NiJ9" not in rendered
    assert "s3cr3t" not in rendered
    assert "tok_999" not in rendered
    assert "[REDACTED]" in rendered


def test_automatic_pre_migration_backup_created_on_upgrade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / ".devstation"
    db_file = data_dir / "devstation.db"
    data_dir.mkdir(parents=True, exist_ok=True)
    log_dir = tmp_path / "logs"

    monkeypatch.setattr(settings, "data_dir", data_dir)
    monkeypatch.setattr(settings, "db_path", db_file)
    monkeypatch.setattr(settings, "log_dir", log_dir)

    agent_root = Path(__file__).resolve().parent.parent
    cfg = Config(str(agent_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(agent_root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    cfg.attributes["skip_logging_config"] = True

    command.upgrade(cfg, "0012")
    eng = create_engine(f"sqlite:///{db_file.as_posix()}")
    with eng.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app_settings (key, value, category, created_at, updated_at) "
                "VALUES ('upgrade_sentinel', 'intact', 'general', '2026-01-01', '2026-01-01')"
            )
        )
    eng.dispose()

    # Upgrading to head automatically captures pre-migration snapshot inside backups/
    init_database(f"sqlite:///{db_file.as_posix()}")

    snaps = list((data_dir / "backups").glob("pre-migration-0012-to-0016-*.db"))
    assert len(snaps) == 1
    chk = sqlite3.connect(str(snaps[0]))
    try:
        res = chk.execute("PRAGMA integrity_check;").fetchone()
        assert res[0].lower() == "ok"
    finally:
        chk.close()

    live = sqlite3.connect(str(db_file))
    try:
        val = live.execute("SELECT value FROM app_settings WHERE key='upgrade_sentinel'").fetchone()
        assert val[0] == "intact"
    finally:
        live.close()


def test_resolved_log_dir_follows_custom_data_dir(tmp_path: Path):
    """Overriding DEVSTATION_DATA_DIR isolates logs into <data_dir>/logs unless log_dir is explicitly set."""
    from config import Settings

    custom_data = (tmp_path / "isolated-portable-data").resolve()
    cfg = Settings(data_dir=custom_data)
    assert cfg.resolved_log_dir == (custom_data / "logs").resolve()

    explicit_logs = (tmp_path / "explicit-logs").resolve()
    cfg_explicit = Settings(data_dir=custom_data, log_dir=explicit_logs)
    assert cfg_explicit.resolved_log_dir == explicit_logs

