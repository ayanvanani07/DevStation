"""Tests for Phase 6 API Workbench HTTP execution, SSRF security, vault, collections, environments, history, and import/export."""

from __future__ import annotations

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select

from database.connection import get_session_factory
from src.integrations.http import request_validator
from src.integrations.http.http_client import OutboundRequestPayload, execute_outbound_request
from src.models.api_workbench import ApiEnvironmentVariable, ApiRequestHistory, ApiSavedRequest, ApiSecret


class _MockEchoHandler(BaseHTTPRequestHandler):
    """Controlled local HTTP test server for end-to-end API Workbench tests."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):  # noqa: A002
        return

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or "0")
        return self.rfile.read(length) if length > 0 else b""

    def _send_json(self, status: int, data: dict, extra_headers: dict | None = None) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _handle_echo(self, method: str) -> None:
        parsed = urlparse(self.path)
        body_bytes = self._read_body()
        if parsed.path == "/redirect-start":
            self.send_response(302)
            self.send_header("Location", "/echo?redirected=1")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if parsed.path == "/html":
            html = b"<html><body><script>alert(1)</script>Hello</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        payload = {
            "status": "healthy",
            "method": method,
            "path": parsed.path,
            "query": parse_qs(parsed.query),
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": body_bytes.decode("utf-8", errors="replace"),
        }
        self._send_json(
            200,
            payload,
            extra_headers={"Set-Cookie": "dev_session=abc123; Path=/", "X-Echo-Reply": "ok"},
        )

    def do_GET(self):  # noqa: N802
        self._handle_echo("GET")

    def do_POST(self):  # noqa: N802
        self._handle_echo("POST")

    def do_PUT(self):  # noqa: N802
        self._handle_echo("PUT")

    def do_PATCH(self):  # noqa: N802
        self._handle_echo("PATCH")

    def do_DELETE(self):  # noqa: N802
        self._handle_echo("DELETE")

    def do_HEAD(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self.send_header("Allow", "GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()


@pytest.fixture(scope="module")
def local_echo_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockEchoHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def test_http_methods_headers_query_and_bodies(client, local_echo_server):
    # GET + query params + custom headers
    res = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "name": "Echo GET",
            "method": "GET",
            "url": f"{local_echo_server}/echo",
            "configuration": {
                "query_params": [{"key": "page", "value": "2", "enabled": True}],
                "headers": [{"key": "X-Custom-Test", "value": "devstation", "enabled": True}],
                "assertions": [
                    {"type": "status_code", "expected": "200", "enabled": True},
                    {"type": "header_exists", "target": "x-echo-reply", "enabled": True},
                    {"type": "json_field_exists", "target": "status", "enabled": True},
                    {"type": "json_field_equals", "target": "status", "expected": "healthy", "enabled": True},
                    {"type": "json_field_type", "target": "query.page", "expected": "array", "enabled": True},
                    {"type": "response_time_ms", "expected": "5000", "enabled": True},
                ],
            },
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status_code"] == 200
    assert body["is_json"] is True
    assert body["assertions"]["total"] == 6
    assert body["assertions"]["failed"] == 0
    parsed = json.loads(body["raw_body"])
    assert parsed["query"]["page"] == ["2"]
    assert parsed["headers"]["x-custom-test"] == "devstation"

    # POST JSON
    post_res = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "method": "POST",
            "url": f"{local_echo_server}/echo",
            "configuration": {
                "body": {"type": "json", "text": '{"hello": "world"}'},
            },
        },
    )
    assert post_res.status_code == 200
    assert json.loads(post_res.json()["raw_body"])["method"] == "POST"

    # PUT form_urlencoded
    put_res = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "method": "PUT",
            "url": f"{local_echo_server}/echo",
            "configuration": {
                "body": {
                    "type": "form_urlencoded",
                    "form_fields": [{"key": "alpha", "value": "beta", "enabled": True}],
                },
            },
        },
    )
    assert put_res.status_code == 200
    assert "alpha=beta" in json.loads(put_res.json()["raw_body"])["body"]

    # PATCH and DELETE
    for method in ("PATCH", "DELETE"):
        m_res = client.post(
            "/api/v1/api-workbench/execute",
            json={"method": method, "url": f"{local_echo_server}/echo"},
        )
        assert m_res.status_code == 200
        assert json.loads(m_res.json()["raw_body"])["method"] == method


def test_environment_resolution_precedence_and_dpapi_redaction(client, local_echo_server):
    col_res = client.post("/api/v1/api-workbench/collections", json={"name": "Vault Col"})
    assert col_res.status_code == 201
    collection_id = col_res.json()["id"]

    # Global environment (lowest precedence)
    g_res = client.post(
        "/api/v1/api-workbench/environments",
        json={
            "name": "Global Vars",
            "scope": "global",
            "variables": [
                {"key": "base_url", "value": local_echo_server, "is_sensitive": False},
                {"key": "secret_tok", "value": "global_secret_val", "is_sensitive": True},
            ],
        },
    )
    assert g_res.status_code == 201

    # Active environment (overrides global)
    env_res = client.post(
        "/api/v1/api-workbench/environments",
        json={
            "name": "Local Env",
            "scope": "environment",
            "is_active": True,
            "variables": [
                {"key": "secret_tok", "value": "super_secret_token_987", "is_sensitive": True},
                {"key": "stage_tag", "value": "env-stage", "is_sensitive": False},
            ],
        },
    )
    assert env_res.status_code == 201
    env_payload = env_res.json()
    # Response must NEVER return raw sensitive variable value
    secret_var = next(v for v in env_payload["variables"] if v["key"] == "secret_tok")
    assert secret_var["has_secret"] is True
    assert secret_var["value"] is None
    assert "super_secret_token_987" not in json.dumps(env_payload)

    # Collection-bound environment (highest precedence)
    c_env_res = client.post(
        "/api/v1/api-workbench/environments",
        json={
            "name": "Collection Override",
            "scope": "collection",
            "collection_id": collection_id,
            "variables": [{"key": "stage_tag", "value": "collection-override", "is_sensitive": False}],
        },
    )
    assert c_env_res.status_code == 201

    # Validate unresolved variables detection
    val_res = client.post(
        "/api/v1/api-workbench/validate",
        json={
            "method": "GET",
            "url": "{{base_url}}/{{missing_var}}",
            "collection_id": collection_id,
        },
    )
    assert val_res.status_code == 200
    assert "missing_var" in val_res.json()["unresolved_variables"]

    # Execute with Bearer auth referencing {{secret_tok}} + query API key
    exec_res = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "name": "Auth Vault Check",
            "method": "GET",
            "url": "{{base_url}}/echo?tag={{stage_tag}}",
            "collection_id": collection_id,
            "configuration": {
                "auth": {"type": "bearer", "token": "{{secret_tok}}"},
                "headers": [{"key": "X-Api-Key", "value": "inline_raw_secret_xyz", "enabled": True}],
            },
        },
    )
    assert exec_res.status_code == 200
    exec_data = exec_res.json()
    parsed = json.loads(exec_data["raw_body"])
    assert parsed["query"]["tag"] == ["collection-override"]
    assert parsed["headers"]["authorization"] == "Bearer super_secret_token_987"

    # Confirm DB has NO plaintext secrets anywhere in variables or history
    with get_session_factory()() as db:
        vars_rows = db.scalars(select(ApiEnvironmentVariable)).all()
        for vr in vars_rows:
            assert "super_secret_token_987" not in (vr.plain_value or "")
        hist_row = db.get(ApiRequestHistory, exec_data["history_id"])
        assert hist_row is not None
        snap_text = json.dumps(hist_row.redacted_request_snapshot)
        assert "super_secret_token_987" not in snap_text
        assert "inline_raw_secret_xyz" not in snap_text
        assert db.scalar(select(ApiSecret)) is not None


def test_saved_request_auth_secret_masked_and_reused(client, local_echo_server):
    # Save request with literal Bearer secret -> persisted encrypted in DPAPI vault
    save_res = client.post(
        "/api/v1/api-workbench/requests",
        json={
            "name": "Protected Route",
            "method": "GET",
            "url": f"{local_echo_server}/echo",
            "configuration": {
                "auth": {"type": "bearer", "token": "literal_bearer_abc123"},
            },
        },
    )
    assert save_res.status_code == 201
    req_data = save_res.json()
    assert req_data["configuration"]["auth"]["has_secret"] is True
    assert "literal_bearer_abc123" not in json.dumps(req_data)

    # Confirm DB saved request config has secret_ref only
    with get_session_factory()() as db:
        row = db.get(ApiSavedRequest, req_data["id"])
        assert row is not None
        assert "literal_bearer_abc123" not in json.dumps(row.request_configuration)

    # Duplicate request works cleanly
    dup_res = client.post(f"/api/v1/api-workbench/requests/{req_data['id']}/duplicate")
    assert dup_res.status_code == 201
    assert dup_res.json()["name"].endswith("(Copy)")

    # Execute saved request by ID uses the DPAPI secret transparently
    run_res = client.post(
        f"/api/v1/api-workbench/requests/{req_data['id']}/execute",
        json={},
    )
    assert run_res.status_code == 200
    assert (
        json.loads(run_res.json()["raw_body"])["headers"]["authorization"]
        == "Bearer literal_bearer_abc123"
    )


def test_request_validation_ssrf_dns_rebinding_redirects_and_limits(client, monkeypatch):
    # 1. Invalid scheme & invalid TLS disable without confirmation
    bad_scheme = client.post(
        "/api/v1/api-workbench/validate",
        json={"method": "GET", "url": "file:///C:/Windows/win.ini"},
    )
    assert bad_scheme.status_code == 200
    assert bad_scheme.json()["valid"] is False

    bad_tls = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "method": "GET",
            "url": "https://example.com",
            "configuration": {"verify_tls": False, "confirm_insecure_tls": False},
        },
    )
    assert bad_tls.status_code == 400

    # 2. Metadata IP 169.254.169.254 blocked even for local_desktop
    meta_res = client.post(
        "/api/v1/api-workbench/execute",
        json={"method": "GET", "url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert meta_res.status_code == 403

    # 3. Remote web client cannot hit loopback/private IPs
    remote_res = client.post(
        "/api/v1/api-workbench/execute",
        headers={"X-DevStation-Client": "remote-web"},
        json={"method": "GET", "url": "http://127.0.0.1:8765/api/v1/health"},
    )
    assert remote_res.status_code == 403

    # 4. DNS rebinding protection: hostname resolving to 127.0.0.1 blocked in remote_web
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))],
    )
    with pytest.raises(request_validator.RequestValidationError) as exc_info:
        request_validator.validate_outbound_url(
            "http://rebind.attacker.example/api",
            client_context="remote_web",
            resolve_dns=True,
        )
    assert exc_info.value.status_code == 403

    # 5. Redirect hop limit & response size cap via MockTransport
    hop_transport = httpx.MockTransport(
        lambda req: httpx.Response(302, headers={"Location": "https://public.example/next"})
    )
    with pytest.raises(request_validator.RequestValidationError) as hop_exc:
        execute_outbound_request(
            OutboundRequestPayload(
                method="GET",
                url="https://public.example/start",
                query_params=[],
                headers={},
                body_type="none",
            ),
            transport=hop_transport,
            skip_dns_check=True,
        )
    assert "Maximum redirect limit" in hop_exc.value.message

    # Redirect targeting metadata IP must be blocked at redirect time
    meta_redirect = httpx.MockTransport(
        lambda req: httpx.Response(
            302, headers={"Location": "http://169.254.169.254/latest/meta-data/"}
        )
    )
    with pytest.raises(request_validator.RequestValidationError) as redir_ssrf:
        execute_outbound_request(
            OutboundRequestPayload(
                method="GET",
                url="https://public.example/start",
                query_params=[],
                headers={},
                body_type="none",
            ),
            transport=meta_redirect,
            skip_dns_check=True,
        )
    assert redir_ssrf.value.status_code == 403

    # Oversized response body truncated cleanly at MAX_RESPONSE_BYTES
    huge_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, content=b"A" * (2 * 1024 * 1024 + 5000))
    )
    huge_parsed = execute_outbound_request(
        OutboundRequestPayload(
            method="GET",
            url="https://public.example/big",
            query_params=[],
            headers={},
            body_type="none",
        ),
        transport=huge_transport,
        skip_dns_check=True,
    )
    assert huge_parsed.truncated is True
    assert huge_parsed.size_bytes == 2 * 1024 * 1024 + 5000

    # Timeout maps cleanly to status_code 504
    def _raise_timeout(req):
        raise httpx.ReadTimeout("timed out")

    timeout_transport = httpx.MockTransport(_raise_timeout)
    with pytest.raises(request_validator.RequestValidationError) as timeout_exc:
        execute_outbound_request(
            OutboundRequestPayload(
                method="GET",
                url="https://public.example/slow",
                query_params=[],
                headers={},
                body_type="none",
                timeout_seconds=1.0,
            ),
            transport=timeout_transport,
            skip_dns_check=True,
        )
    assert timeout_exc.value.status_code == 504


def test_redirects_html_notice_and_history_crud(client, local_echo_server):
    redir_res = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "name": "Redirect Hop",
            "method": "GET",
            "url": f"{local_echo_server}/redirect-start",
        },
    )
    assert redir_res.status_code == 200
    assert redir_res.json()["final_url"].endswith("/echo?redirected=1")

    html_res = client.post(
        "/api/v1/api-workbench/execute",
        json={
            "name": "HTML Response",
            "method": "GET",
            "url": f"{local_echo_server}/html",
        },
    )
    assert html_res.status_code == 200
    assert html_res.json()["is_html"] is True
    assert "never rendered as active dom" in (html_res.json()["notice"] or "").lower()

    hist_list = client.get("/api/v1/api-workbench/history")
    assert hist_list.status_code == 200
    assert len(hist_list.json()) >= 2
    first_id = hist_list.json()[0]["id"]

    hist_detail = client.get(f"/api/v1/api-workbench/history/{first_id}")
    assert hist_detail.status_code == 200
    assert "redacted_request_snapshot" in hist_detail.json()

    del_one = client.delete(f"/api/v1/api-workbench/history/{first_id}")
    assert del_one.status_code == 200

    clear_all = client.delete("/api/v1/api-workbench/history")
    assert clear_all.status_code == 200
    assert client.get("/api/v1/api-workbench/history").json() == []


def test_collections_folders_and_postman_openapi_import_export(client):
    postman_doc = {
        "info": {
            "name": "Imported Postman Service",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": [
            {
                "name": "Health Folder",
                "item": [
                    {
                        "name": "Get Health",
                        "event": [{"listen": "test", "script": {"exec": ["pm.test()"]}}],
                        "request": {
                            "method": "GET",
                            "url": "http://127.0.0.1:8765/api/v1/health",
                            "header": [{"key": "Accept", "value": "application/json"}],
                        },
                    }
                ],
            }
        ],
    }

    # Preview import only (should not create DB collection)
    preview_res = client.post(
        "/api/v1/api-workbench/import",
        json={"format": "auto", "content": json.dumps(postman_doc), "preview_only": True},
    )
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert preview["detected_format"] == "postman_v2_1"
    assert preview["imported_collection_id"] is None
    assert preview["requests_count"] == 1
    assert len(preview["unsupported_features"]) >= 1  # test script skipped safely

    # Commit Postman import
    imp_res = client.post(
        "/api/v1/api-workbench/import",
        json={"format": "auto", "content": json.dumps(postman_doc), "preview_only": False},
    )
    assert imp_res.status_code == 200
    col_id = imp_res.json()["imported_collection_id"]
    assert col_id is not None

    # Export as OpenAPI 3.0.3 & Postman v2.1
    exp_oa = client.post(
        "/api/v1/api-workbench/export",
        json={"collection_id": col_id, "format": "openapi_3"},
    )
    assert exp_oa.status_code == 200
    exported_oa = exp_oa.json()["content"]
    assert exported_oa["openapi"] == "3.0.3"
    assert "/api/v1/health" in exported_oa["paths"]

    # Import OpenAPI YAML document
    openapi_yaml = """
openapi: 3.0.3
info:
  title: Sample YAML API
  version: 1.0.0
servers:
  - url: http://127.0.0.1:8765
paths:
  /api/v1/version:
    get:
      summary: Agent Version
      tags:
        - System
      responses:
        "200":
          description: OK
"""
    oa_res = client.post(
        "/api/v1/api-workbench/import",
        json={"format": "openapi_3", "content": openapi_yaml, "preview_only": False},
    )
    assert oa_res.status_code == 200
    assert oa_res.json()["detected_format"] == "openapi_3"
    assert oa_res.json()["requests_count"] == 1

    # Invalid import rejected
    bad_imp = client.post(
        "/api/v1/api-workbench/import",
        json={"format": "auto", "content": "{not valid", "preview_only": True},
    )
    assert bad_imp.status_code == 400
