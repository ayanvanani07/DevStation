"""Tests for Universal System Intelligence Phase 1, Centralized Versioning, Handshake & Alembic 0016."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from config import load_version_manifest, settings
from src.security.auth_service import reset_cached_signing_key_for_tests
from src.security.pairing_service import reset_pairing_rate_limits
from src.system.adapters.linux_adapter import LinuxPlatformAdapter, parse_os_release
from src.system.adapters.macos_adapter import MacOSPlatformAdapter
from src.system.adapters.windows_adapter import WindowsPlatformAdapter
from src.system.contracts import CapabilityState, PlatformFamily
from src.system.registry import get_capability_registry, get_platform_adapter_registry
from src.versioning.service import (
    ArtifactVerificationService,
    VersionService,
    compare_semver,
)


@pytest.fixture(autouse=True)
def _reset_auth(monkeypatch: pytest.MonkeyPatch):
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()
    monkeypatch.setattr(settings, "desktop_token", "sys-test-desktop-token")
    monkeypatch.setattr(settings, "require_auth", False)
    yield
    reset_pairing_rate_limits()
    reset_cached_signing_key_for_tests()


def test_centralized_version_manifest_and_semver_precedence():
    manifest = load_version_manifest()
    assert manifest["version"] == settings.app_version
    assert manifest["schemaVersion"] == settings.schema_version == "0016"

    runtime = VersionService.get_manifest()
    assert runtime["version"] == "1.0.0-rc.2"
    assert runtime["api_version"] == "1.0.0"
    assert "windows" in runtime["supported_platforms"]
    assert "macos" in runtime["supported_platforms"]
    assert "linux" in runtime["supported_platforms"]

    assert compare_semver("1.0.0", "1.0.0-rc.1") == 1
    assert compare_semver("1.0.0-rc.2", "1.0.0-rc.1") == 1
    assert compare_semver("1.0.0-rc.1", "1.0.0-beta.4") == 1
    assert compare_semver("1.1.0", "1.0.0") == 1
    assert compare_semver("1.0.0-rc.1", "1.0.0-rc.1") == 0


def test_platform_adapters_and_truthful_contract_separation():
    reg = get_platform_adapter_registry()
    assert reg.resolve_active_adapter("Windows").platform_family == PlatformFamily.WINDOWS
    assert reg.resolve_active_adapter("Darwin").platform_family == PlatformFamily.MACOS
    assert reg.resolve_active_adapter("Linux").platform_family == PlatformFamily.LINUX

    win = WindowsPlatformAdapter()
    win_info = win.inspect_platform()
    assert win_info.platform_family == PlatformFamily.WINDOWS
    assert win.inspect_privileges().elevation_mechanism == "uac"

    mac = MacOSPlatformAdapter()
    mac_meta = mac.metadata(active=False)
    assert mac_meta.runtime_verified_on_host is False
    assert mac_meta.verification_status == "contract_only"

    linux = LinuxPlatformAdapter()
    assert linux.metadata(active=False).verification_status == "contract_only"
    parsed_distro = parse_os_release('ID=ubuntu\nPRETTY_NAME="Ubuntu 24.04.1 LTS"\n')
    assert parsed_distro["ID"] == "ubuntu"
    assert parsed_distro["PRETTY_NAME"] == "Ubuntu 24.04.1 LTS"


def test_capability_registry_distinguishes_desktop_and_paired_web_client():
    cap_reg = get_capability_registry()
    adapter = get_platform_adapter_registry().resolve_active_adapter("Windows")

    desktop_caps = {c.capability_id: c for c in cap_reg.evaluate_all(adapter, is_desktop_client=True)}
    web_caps = {c.capability_id: c for c in cap_reg.evaluate_all(adapter, is_desktop_client=False)}

    assert desktop_caps["core.agent"].state == CapabilityState.SUPPORTED
    assert desktop_caps["desktop.folder_open"].state == CapabilityState.SUPPORTED
    assert web_caps["desktop.folder_open"].state == CapabilityState.DISABLED_BY_POLICY
    assert web_caps["updates.installer"].state == CapabilityState.DISABLED_BY_POLICY


def test_system_platform_capabilities_compatibility_and_release_routes(client):
    plat_res = client.get("/api/v1/system/platform")
    assert plat_res.status_code == 200
    plat_data = plat_res.json()
    assert plat_data["active_adapter_id"]
    assert len(plat_data["adapters"]) == 3
    assert plat_data["summary"]["total"] >= 10

    cap_res = client.get("/api/v1/system/capabilities?category=core")
    assert cap_res.status_code == 200
    assert cap_res.json()["capabilities"][0]["capability_id"] == "core.agent"

    ver_res = client.get("/api/v1/system/version")
    assert ver_res.status_code == 200
    ver_json = ver_res.json()
    assert ver_json["manifest"]["version"] == "1.0.0-rc.2"
    assert ver_json["migration_safety"]["head_revision"] == "0016"

    compat_ok = client.get(
        "/api/v1/system/compatibility",
        params={"client_version": "1.0.0-rc.2", "client_type": "desktop", "expected_api_version": "1.0.0"},
    )
    assert compat_ok.status_code == 200
    assert compat_ok.json()["compatible"] is True
    assert compat_ok.json()["severity"] == "ok"

    compat_old = client.get(
        "/api/v1/system/compatibility",
        params={"client_version": "0.1.0", "client_type": "desktop", "expected_api_version": "1.0.0"},
    )
    assert compat_old.status_code == 200
    assert compat_old.json()["compatible"] is False
    assert compat_old.json()["severity"] == "incompatible"

    notes_res = client.get("/api/v1/system/release-notes")
    assert notes_res.status_code == 200
    notes = notes_res.json()
    assert any(n["version"] == "1.0.0-rc.2" and n["is_current"] is True for n in notes)


def test_release_channel_updates_and_paired_web_restrictions(client, monkeypatch: pytest.MonkeyPatch):
    upd_channel = client.put("/api/v1/system/updates/channel", json={"channel": "rc"})
    assert upd_channel.status_code == 200
    assert upd_channel.json()["channel"] == "rc"

    upd_status = client.get("/api/v1/system/updates")
    assert upd_status.status_code == 200
    assert upd_status.json()["preferred_channel"] == "rc"
    assert upd_status.json()["migration_safe"] is True

    # Reset back to manual cleanly and verify validation
    bad_ch = client.put("/api/v1/system/updates/channel", json={"channel": "invalid-chan"})
    assert bad_ch.status_code == 400
    client.put("/api/v1/system/updates/channel", json={"channel": "manual"})

    # When require_auth is enforced and caller has paired web scope without desktop token, channel mutation is forbidden
    monkeypatch.setattr(settings, "require_auth", True)
    init = client.post(
        "/api/v1/pairing/initiate",
        json={"expires_in_seconds": 120},
        headers={"X-DevStation-Desktop-Token": "sys-test-desktop-token"},
    ).json()
    req = client.post(
        "/api/v1/pairing/request",
        json={
            "pairing_code": init["pairing_code"],
            "device_name": "Web Reader",
            "device_id": "web-reader-sys-01",
            "requested_scopes": ["system.read"],
        },
    ).json()
    client.post(
        f"/api/v1/pairing/approve/{req['challenge_id']}",
        json={"approved_scopes": ["system.read"]},
        headers={"X-DevStation-Desktop-Token": "sys-test-desktop-token"},
    )
    tok = client.post(
        "/api/v1/pairing/exchange",
        json={"challenge_id": req["challenge_id"], "claim_secret": req["claim_secret"]},
    ).json()["access_token"]

    web_headers = {"Authorization": f"Bearer {tok}"}
    web_caps = client.get("/api/v1/system/capabilities", headers=web_headers)
    assert web_caps.status_code == 200
    assert web_caps.json()["client_context"] == "paired_web"

    web_mutate = client.put(
        "/api/v1/system/updates/channel",
        json={"channel": "stable"},
        headers=web_headers,
    )
    assert web_mutate.status_code == 403


def test_artifact_verification_and_https_update_manifest(client, monkeypatch: pytest.MonkeyPatch):
    valid_sha = "a" * 64
    signed_asset = ArtifactVerificationService.inspect_asset(
        {
            "assets": [
                {
                    "platform": "windows",
                    "arch": "x64",
                    "name": "DevStation-Setup-1.1.0.exe",
                    "url": "https://releases.example.com/DevStation-Setup-1.1.0.exe",
                    "sha256": valid_sha,
                    "signed": True,
                    "signature_url": "https://releases.example.com/DevStation-Setup-1.1.0.exe.sig",
                }
            ]
        },
        platform_family="windows",
        arch="x64",
        require_signature=True,
    )
    assert signed_asset["signature_status"] == "verified_signed_metadata"

    insecure_asset = ArtifactVerificationService.inspect_asset(
        {
            "assets": [
                {
                    "platform": "windows",
                    "arch": "x64",
                    "url": "http://insecure.example.com/DevStation.exe",
                    "sha256": valid_sha,
                }
            ]
        },
        platform_family="windows",
        arch="x64",
        require_signature=True,
    )
    assert insecure_asset["signature_status"] == "rejected_insecure_url"
    assert insecure_asset["download_url"] is None

    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "version": "1.1.0",
                "release_notes": "Universal System Intelligence release",
                "assets": [
                    {
                        "platform": "windows",
                        "arch": "x64",
                        "name": "DevStation-Setup-1.1.0.exe",
                        "url": "https://releases.example.com/DevStation-Setup-1.1.0.exe",
                        "sha256": valid_sha,
                        "signed": False,
                    }
                ],
            }

    monkeypatch.setattr(settings, "update_manifest_url", "https://updates.example.com/latest.json")
    with patch.object(httpx, "get", return_value=_FakeResp()):
        res = client.get("/api/v1/system/updates")
    assert res.status_code == 200
    body = res.json()
    assert body["update_available"] is True
    assert body["latest_version"] == "1.1.0"
    assert body["signature_status"] == "checksum_only_untrusted_for_auto_install"


def test_alembic_0015_0016_upgrade_and_downgrade(tmp_path: Path):
    """Migration 0016 must upgrade cleanly from 0015 and downgrade cleanly back to 0015."""
    agent_root = Path(__file__).resolve().parent.parent
    db_file = tmp_path / "mig_0016.db"
    cfg = Config(str(agent_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(agent_root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    cfg.attributes["skip_logging_config"] = True

    command.upgrade(cfg, "0015")
    eng = create_engine(f"sqlite:///{db_file.as_posix()}")
    command.upgrade(cfg, "0016")

    tables_after_up = set(inspect(eng).get_table_names())
    assert {
        "system_profiles",
        "platform_adapter_statuses",
        "capability_assessments",
        "release_channel_preferences",
        "release_note_entries",
    }.issubset(tables_after_up)

    command.downgrade(cfg, "0015")
    tables_after_down = set(inspect(eng).get_table_names())
    assert "system_profiles" not in tables_after_down
    with eng.connect() as conn:
        rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert rev == "0015"
    eng.dispose()
