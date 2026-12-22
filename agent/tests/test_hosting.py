"""Tests for Phase 8 Hosting & Deployment providers, sync, DPAPI vault, deployments, logs, and env vars."""

from __future__ import annotations

import json

import httpx
import pytest
from sqlalchemy import func, select

from database.connection import get_session_factory
from src.integrations.hosting.base import normalize_deployment_status
from src.integrations.hosting.registry import get_hosting_adapter, list_provider_capabilities
from src.models.api_workbench import ApiSecret
from src.models.hosting import Deployment, EnvironmentVariableReference, HostingConnection
from src.services.hosting_connection_service import set_hosting_transport_override


@pytest.fixture(autouse=True)
def reset_transport():
    yield
    set_hosting_transport_override(None)


def test_provider_registry_and_status_normalization():
    caps = {c["provider"]: c for c in list_provider_capabilities()}
    assert set(caps.keys()) == {"vercel", "netlify", "github_pages"}
    assert caps["vercel"]["can_cancel_deployment"] is True
    assert caps["vercel"]["can_manage_env_vars"] is True
    assert caps["github_pages"]["can_cancel_deployment"] is False
    assert caps["github_pages"]["can_manage_env_vars"] is False

    with pytest.raises(Exception):
        get_hosting_adapter("unknown_cloud")

    assert normalize_deployment_status("vercel", "QUEUED") == "Queued"
    assert normalize_deployment_status("vercel", "BUILDING") == "Building"
    assert normalize_deployment_status("netlify", "uploading") == "Deploying"
    assert normalize_deployment_status("vercel", "READY") == "Ready"
    assert normalize_deployment_status("github_pages", "errored") == "Failed"
    assert normalize_deployment_status("netlify", "skipped") == "Canceled"
    assert normalize_deployment_status("vercel", "weird_state") == "Unknown"


def test_vercel_connection_sync_import_deploy_logs_cancel_and_env_vars(client):
    vercel_state = {"deploy_state": "BUILDING"}

    def _handler(req: httpx.Request) -> httpx.Response:
        path = req.url.path
        if path == "/v2/user":
            return httpx.Response(200, json={"user": {"id": "usr_1", "username": "dev_ayan", "email": "dev@example.com"}})
        if path == "/v9/projects":
            return httpx.Response(
                200,
                json={
                    "projects": [
                        {
                            "id": "prj_web_1",
                            "name": "devstation-web",
                            "framework": "vite",
                            "buildCommand": "npm run build",
                            "outputDirectory": "dist",
                            "link": {
                                "type": "github",
                                "org": "ayanvanani07",
                                "repo": "DevStation",
                                "repoId": 12345,
                                "productionBranch": "main",
                            },
                            "targets": {"production": {"url": "devstation.vercel.app"}},
                        }
                    ]
                },
            )
        if path == "/v9/projects/prj_web_1" and req.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "prj_web_1",
                    "name": "devstation-web",
                    "framework": "vite",
                    "buildCommand": "npm run build",
                    "outputDirectory": "dist",
                    "link": {"type": "github", "org": "ayanvanani07", "repo": "DevStation", "repoId": 12345, "productionBranch": "main"},
                    "targets": {"production": {"url": "devstation.vercel.app"}},
                },
            )
        if path == "/v9/projects/prj_web_1" and req.method == "PATCH":
            body = json.loads(req.content)
            return httpx.Response(
                200,
                json={
                    "id": "prj_web_1",
                    "name": "devstation-web",
                    "framework": body.get("framework", "vite"),
                    "buildCommand": body.get("buildCommand", "npm run build"),
                    "outputDirectory": "dist",
                    "link": {"type": "github", "org": "ayanvanani07", "repo": "DevStation", "repoId": 12345, "productionBranch": "main"},
                    "targets": {"production": {"url": "devstation.vercel.app"}},
                },
            )
        if path == "/v6/deployments":
            return httpx.Response(
                200,
                json={
                    "deployments": [
                        {
                            "uid": "dpl_hist_1",
                            "readyState": "READY",
                            "url": "devstation-abc.vercel.app",
                            "target": "production",
                            "createdAt": 1700000000000,
                            "ready": 1700000050000,
                            "meta": {"githubCommitRef": "main", "githubCommitSha": "abc1234567890"},
                        }
                    ]
                },
            )
        if path == "/v13/deployments" and req.method == "POST":
            return httpx.Response(
                200,
                json={
                    "id": "dpl_new_2",
                    "readyState": vercel_state["deploy_state"],
                    "url": "devstation-new2.vercel.app",
                    "target": "production",
                    "createdAt": 1700000100000,
                    "meta": {"githubCommitRef": "main"},
                },
            )
        if path == "/v13/deployments/dpl_new_2" and req.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "dpl_new_2",
                    "readyState": "READY",
                    "url": "devstation-new2.vercel.app",
                    "target": "production",
                    "createdAt": 1700000100000,
                    "ready": 1700000160000,
                },
            )
        if path == "/v12/deployments/dpl_new_2/cancel":
            return httpx.Response(
                200,
                json={"id": "dpl_new_2", "readyState": "CANCELED", "target": "production"},
            )
        if path == "/v2/deployments/dpl_new_2/events":
            return httpx.Response(
                200,
                json=[{"text": "Running build command..."}, {"text": "Build completed."}],
            )
        if path == "/v9/projects/prj_web_1/env" and req.method == "GET":
            return httpx.Response(
                200,
                json={
                    "envs": [
                        {
                            "id": "env_1",
                            "key": "API_SECRET_KEY",
                            "value": "raw_provider_secret_should_mask",
                            "type": "encrypted",
                            "target": ["production"],
                        }
                    ]
                },
            )
        if path == "/v10/projects/prj_web_1/env" and req.method == "POST":
            return httpx.Response(200, json={"created": {"id": "env_2"}})
        if path == "/v9/projects/prj_web_1/env/env_2" and req.method == "PATCH":
            return httpx.Response(200, json={"id": "env_2"})
        if path == "/v9/projects/prj_web_1/env/env_2" and req.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(404, json={"error": {"message": f"Unhandled {path}"}})

    set_hosting_transport_override(httpx.MockTransport(_handler))

    # 1. Create Vercel connection -> DPAPI encrypts token, never exposed in JSON
    secret_token = "vcp_SuperSecretToken_9988"
    conn_res = client.post(
        "/api/v1/hosting/connections",
        json={"provider": "vercel", "name": "My Vercel", "api_token": secret_token},
    )
    assert conn_res.status_code == 201
    conn_data = conn_res.json()
    assert conn_data["connection_status"] == "connected"
    assert conn_data["account_name"] == "dev_ayan"
    assert secret_token not in json.dumps(conn_data)
    conn_id = conn_data["id"]

    with get_session_factory()() as db:
        row = db.get(HostingConnection, conn_id)
        assert row is not None and (row.credential_reference or "").startswith("vault:")
        assert db.scalar(select(ApiSecret)) is not None

    # 2. Sync & Import project
    sync_res = client.post(f"/api/v1/hosting/connections/{conn_id}/sync")
    assert sync_res.status_code == 200
    assert sync_res.json()["remote_projects_found"] == 1

    imp_res = client.post(
        "/api/v1/hosting/projects/import",
        json={"hosting_connection_id": conn_id, "provider_project_ids": ["prj_web_1"]},
    )
    assert imp_res.status_code == 201
    hp_id = imp_res.json()[0]["id"]

    # Repeated sync must NOT duplicate deployment rows
    client.post(f"/api/v1/hosting/projects/{hp_id}/sync")
    with get_session_factory()() as db:
        cnt = db.scalar(select(func.count(Deployment.id)).where(Deployment.hosted_project_id == hp_id))
        assert cnt == 1

    # 3. Trigger deployment requires confirmation
    unconfirmed = client.post(
        f"/api/v1/hosting/projects/{hp_id}/deployments",
        json={"branch": "main", "environment": "production", "confirm_deploy": False},
    )
    assert unconfirmed.status_code == 409

    triggered = client.post(
        f"/api/v1/hosting/projects/{hp_id}/deployments",
        json={"branch": "main", "environment": "production", "confirm_deploy": True},
    )
    assert triggered.status_code == 201
    dep_id = triggered.json()["id"]
    assert triggered.json()["deployment_status"] == "Building"

    # Fetch logs & cancel & refresh
    logs_res = client.get(f"/api/v1/hosting/deployments/{dep_id}/logs")
    assert logs_res.status_code == 200
    assert len(logs_res.json()["lines"]) == 2

    cancel_res = client.post(
        f"/api/v1/hosting/deployments/{dep_id}/cancel",
        json={"confirm_cancel": True},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["deployment_status"] == "Canceled"

    refresh_res = client.post(f"/api/v1/hosting/deployments/{dep_id}/refresh")
    assert refresh_res.status_code == 200
    assert refresh_res.json()["deployment_status"] == "Ready"

    # 4. Update remote config requires confirmation
    cfg_unconf = client.patch(
        f"/api/v1/hosting/projects/{hp_id}",
        json={"config_patch": {"build_command": "pnpm build"}, "confirm_provider_update": False},
    )
    assert cfg_unconf.status_code == 409
    cfg_ok = client.patch(
        f"/api/v1/hosting/projects/{hp_id}",
        json={"config_patch": {"build_command": "pnpm build"}, "confirm_provider_update": True},
    )
    assert cfg_ok.status_code == 200
    assert cfg_ok.json()["configuration_metadata"]["build_command"] == "pnpm build"

    # 5. Environment variables list (masked!), create, update (confirm_replace), delete
    env_list = client.get(f"/api/v1/hosting/projects/{hp_id}/environment-variables")
    assert env_list.status_code == 200
    assert env_list.json()[0]["masked_value"] == "••••••••"
    assert "raw_provider_secret_should_mask" not in json.dumps(env_list.json())

    env_new = client.post(
        f"/api/v1/hosting/projects/{hp_id}/environment-variables",
        json={"variable_name": "PUBLIC_URL", "value": "val_1", "environment": "production", "is_secret": True},
    )
    assert env_new.status_code == 201
    var_id = env_new.json()["id"]

    # Confirm secret value is NOT stored inside EnvironmentVariableReference
    with get_session_factory()() as db:
        ev_row = db.get(EnvironmentVariableReference, var_id)
        assert ev_row is not None and not hasattr(ev_row, "value")

    assert client.patch(
        f"/api/v1/hosting/environment-variables/{var_id}",
        json={"value": "val_2", "confirm_replace": False},
    ).status_code == 409

    assert client.patch(
        f"/api/v1/hosting/environment-variables/{var_id}",
        json={"value": "val_2", "confirm_replace": True},
    ).status_code == 200

    assert client.delete(f"/api/v1/hosting/environment-variables/{var_id}").status_code == 200


def test_github_pages_unsupported_capabilities_rate_limit_and_auth_expiry(client):
    def _gh_handler(req: httpx.Request) -> httpx.Response:
        path = req.url.path
        if path == "/user":
            if req.headers.get("Authorization") == "Bearer expired_tok":
                return httpx.Response(401, json={"message": "Bad credentials expired_tok"})
            return httpx.Response(200, json={"id": 77, "login": "ayanvanani07", "name": "Ayan"})
        if path == "/user/repos":
            return httpx.Response(
                200,
                json=[{"name": "portfolio", "full_name": "ayanvanani07/portfolio", "has_pages": True, "html_url": "https://github.com/ayanvanani07/portfolio"}],
            )
        if path == "/repos/ayanvanani07/portfolio/pages":
            return httpx.Response(
                200,
                json={"html_url": "https://ayanvanani07.github.io/portfolio/", "build_type": "legacy", "source": {"branch": "main", "path": "/"}},
            )
        if path == "/repos/ayanvanani07/portfolio/pages/builds":
            if req.method == "POST":
                return httpx.Response(429, headers={"Retry-After": "30"}, json={"message": "rate limit"})
            return httpx.Response(
                200,
                json=[{"url": "https://api.github.com/repos/ayanvanani07/portfolio/pages/builds/501", "status": "built", "commit": "deadbeef123456"}],
            )
        return httpx.Response(404)

    set_hosting_transport_override(httpx.MockTransport(_gh_handler))

    # Expired token failure must redact token and never store unverified bad connection if verify_on_create=True
    bad_conn = client.post(
        "/api/v1/hosting/connections",
        json={"provider": "github_pages", "name": "Expired GH", "api_token": "expired_tok"},
    )
    assert bad_conn.status_code == 401
    assert "expired_tok" not in bad_conn.text

    # Connect & import GitHub Pages
    ok_conn = client.post(
        "/api/v1/hosting/connections",
        json={"provider": "github_pages", "name": "GitHub Pages", "api_token": "ghp_valid_1234"},
    )
    assert ok_conn.status_code == 201
    cid = ok_conn.json()["id"]

    imp = client.post(
        "/api/v1/hosting/projects/import",
        json={"hosting_connection_id": cid, "provider_project_ids": ["ayanvanani07/portfolio"]},
    )
    assert imp.status_code == 201
    pid = imp.json()[0]["id"]
    dep_id = imp.json()[0]["latest_deployment"]["id"]

    # Rate limit surfaced cleanly
    rl = client.post(
        f"/api/v1/hosting/projects/{pid}/deployments",
        json={"confirm_deploy": True},
    )
    assert rl.status_code == 429

    # Unsupported GitHub Pages endpoints return 501 explicitly
    assert client.post(f"/api/v1/hosting/deployments/{dep_id}/cancel", json={"confirm_cancel": True}).status_code == 501
    assert client.get(f"/api/v1/hosting/deployments/{dep_id}/logs").status_code == 501
    assert client.get(f"/api/v1/hosting/projects/{pid}/environment-variables").status_code == 501

    # Disconnect & delete local link cleanly
    dis = client.patch(f"/api/v1/hosting/connections/{cid}", json={"action": "disconnect"})
    assert dis.status_code == 200
    assert dis.json()["connection_status"] == "disconnected"
    assert client.delete(f"/api/v1/hosting/projects/{pid}").status_code == 200
