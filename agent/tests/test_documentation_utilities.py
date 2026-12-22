"""Phase 11 tests: documentation discovery, sanitization, file safety, generator, OpenAPI, snippets, search, and utilities."""

from __future__ import annotations

import base64
import json
from pathlib import Path


def _register_project(client, path: Path, name: str = "DocProj") -> int:
    res = client.post(
        "/api/v1/projects",
        json={"name": name, "path": str(path), "description": "Phase 11 test project"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_discovery_ignores_deps_secrets_binary_and_allows_extra_ignores(client, tmp_path: Path) -> None:
    proj = tmp_path / "doc_repo"
    (proj / "docs").mkdir(parents=True)
    (proj / "node_modules" / "pkg").mkdir(parents=True)
    (proj / "custom_gen").mkdir()

    (proj / "README.md").write_text("# DocRepo\n\nWelcome to DocRepo.\n", encoding="utf-8")
    (proj / "docs" / "architecture.md").write_text("# Architecture\n\nCore pipeline notes.\n", encoding="utf-8")
    (proj / "node_modules" / "pkg" / "README.md").write_text("# Dependency\nShould be ignored.\n", encoding="utf-8")
    (proj / "custom_gen" / "generated.md").write_text("# Generated\nCustom ignored dir.\n", encoding="utf-8")
    (proj / ".env").write_text("SECRET_API_KEY=do_not_leak_this_secret\n", encoding="utf-8")
    (proj / ".env.example").write_text("PUBLIC_PORT=8080\nSECRET_API_KEY=\n", encoding="utf-8")
    (proj / "docs" / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    (proj / "docs" / "huge.md").write_text("# Huge\n" + ("x" * 600_000), encoding="utf-8")

    pid = _register_project(client, proj, "DocRepo")

    disc = client.get(f"/api/v1/documentation/projects/{pid}/files?ignore_dirs=custom_gen")
    assert disc.status_code == 200
    body = disc.json()
    paths = [f["file_path"] for f in body["files"]]
    assert "README.md" in paths
    assert "docs/architecture.md" in paths
    assert ".env.example" in paths
    assert "node_modules/pkg/README.md" not in paths
    assert "custom_gen/generated.md" not in paths
    assert ".env" not in paths
    assert "docs/image.png" not in paths

    # Tree and path traversal / secret read protections
    tree = client.get(f"/api/v1/documentation/projects/{pid}/tree?ignore_dirs=custom_gen")
    assert tree.status_code == 200
    assert any(n["name"] == "docs" for n in tree.json())

    traversal = client.get(f"/api/v1/documentation/file?project_id={pid}&path=../../etc/passwd")
    assert traversal.status_code == 400

    secret_read = client.get(f"/api/v1/documentation/file?project_id={pid}&path=.env")
    assert secret_read.status_code == 403

    oversized = client.get(f"/api/v1/documentation/file?project_id={pid}&path=docs/huge.md")
    assert oversized.status_code == 413

    # Config inspector exposes .env.example variable names but never .env values
    cfgs = client.get(f"/api/v1/documentation/projects/{pid}/configurations").json()
    assert any(c["file_path"] == ".env.example" for c in cfgs)
    assert "do_not_leak_this_secret" not in json.dumps(cfgs)

    # Search excludes secrets completely
    secret_search = client.get(f"/api/v1/documentation/projects/{pid}/search?q=do_not_leak_this_secret")
    assert secret_search.status_code == 200
    assert secret_search.json() == []

    heading_search = client.get(f"/api/v1/documentation/projects/{pid}/search?q=Architecture")
    assert heading_search.status_code == 200
    assert any(item["file_path"] == "docs/architecture.md" for item in heading_search.json())


def test_markdown_sanitization_file_write_and_generator_overwrite_confirmation(client, tmp_path: Path) -> None:
    proj = tmp_path / "md_repo"
    proj.mkdir()
    (proj / "README.md").write_text("# Existing README\n", encoding="utf-8")
    pid = _register_project(client, proj, "MdRepo")

    # Sanitization blocks <script>, javascript: links, and remote http images by default
    md = (
        "# Title\n\n"
        "<script>alert('xss')</script>\n\n"
        "[Bad](javascript:alert(1))\n\n"
        "![Remote](https://evil.example.com/tracker.png)\n\n"
        "- [x] Sanitized Task\n"
    )
    prev = client.post(
        "/api/v1/documentation/file/preview",
        json={"content": md, "project_id": pid, "allow_external_images": False},
    )
    assert prev.status_code == 200
    html = prev.json()["sanitized_html"]
    assert "<script>" not in html
    assert "javascript:" not in html
    assert "https://evil.example.com/tracker.png" not in html
    assert "Sanitized Task" in html

    # Overwriting existing README.md via create or generate requires explicit confirmation (409)
    gen_preview = client.post(
        "/api/v1/documentation/generate/preview",
        json={
            "project_id": pid,
            "template_type": "readme",
            "destination_path": "README.md",
            "fields": {"install_command": "pip install -r requirements.txt"},
        },
    )
    assert gen_preview.status_code == 200
    assert "MdRepo" in gen_preview.json()["generated_markdown"]
    assert "dev_command" in gen_preview.json()["missing_fields"]

    gen_blocked = client.post(
        "/api/v1/documentation/generate",
        json={
            "project_id": pid,
            "template_type": "readme",
            "destination_path": "README.md",
            "confirm_overwrite": False,
            "fields": {"install_command": "pip install -r requirements.txt"},
        },
    )
    assert gen_blocked.status_code == 409
    assert (proj / "README.md").read_text(encoding="utf-8") == "# Existing README\n"

    gen_confirmed = client.post(
        "/api/v1/documentation/generate",
        json={
            "project_id": pid,
            "template_type": "readme",
            "destination_path": "README.md",
            "confirm_overwrite": True,
            "fields": {"install_command": "pip install -r requirements.txt"},
        },
    )
    assert gen_confirmed.status_code == 201
    assert gen_confirmed.json()["saved"] is True
    assert "pip install -r requirements.txt" in (proj / "README.md").read_text(encoding="utf-8")


def test_openapi_inspector_and_snippet_persistence(client, tmp_path: Path) -> None:
    proj = tmp_path / "api_repo"
    proj.mkdir()
    spec_yaml = """
openapi: "3.0.3"
info:
  title: Orders API
  version: "1.2.0"
servers:
  - url: https://api.example.com/v1
paths:
  /orders:
    get:
      tags: [orders]
      summary: List orders
      parameters:
        - name: status
          in: query
          required: true
          schema:
            type: string
      responses:
        "200":
          description: OK
"""
    (proj / "openapi.yaml").write_text(spec_yaml, encoding="utf-8")
    pid = _register_project(client, proj, "ApiRepo")

    listed = client.get(f"/api/v1/documentation/projects/{pid}/openapi")
    assert listed.status_code == 200
    docs = listed.json()
    assert len(docs) == 1
    assert docs[0]["valid"] is True
    assert docs[0]["endpoint_count"] == 1

    detail = client.get(f"/api/v1/documentation/openapi/{docs[0]['document_id']}")
    assert detail.status_code == 200
    ep = detail.json()["endpoints"][0]
    assert ep["method"] == "GET"
    assert ep["workbench_prefill"]["url"] == "https://api.example.com/v1/orders"

    bad_spec = client.post("/api/v1/documentation/openapi/validate", json={"content": "swagger: '2.0'\npaths: {}"})
    assert bad_spec.status_code == 200
    assert bad_spec.json()["valid"] is False

    # Snippet CRUD + export
    snip = client.post(
        "/api/v1/snippets",
        json={
            "title": "Health Check Curl",
            "language": "bash",
            "code_content": "curl http://127.0.0.1:8765/api/v1/health",
            "tags": ["health", "curl"],
            "is_favorite": True,
            "project_id": pid,
        },
    )
    assert snip.status_code == 201
    sid = snip.json()["id"]

    filtered = client.get("/api/v1/snippets?language=bash&favorites_only=true")
    assert filtered.status_code == 200 and len(filtered.json()) == 1

    exported = client.get("/api/v1/snippets/export?format=markdown")
    assert exported.status_code == 200
    assert "Health Check Curl" in exported.json()["content"]

    del_s = client.delete(f"/api/v1/snippets/{sid}")
    assert del_s.status_code == 200


def test_server_utilities_yaml_hash_regex_and_jwt_non_verification(client) -> None:
    y_to_j = client.post("/api/v1/utilities/yaml", json={"content": "a: 1\nb: hello\n", "mode": "yaml_to_json"})
    assert y_to_j.status_code == 200
    assert json.loads(y_to_j.json()["output"]) == {"a": 1, "b": "hello"}

    j_to_y = client.post("/api/v1/utilities/yaml", json={"content": '{"x": true}', "mode": "json_to_yaml"})
    assert j_to_y.status_code == 200
    assert "x: true" in j_to_y.json()["output"]

    h = client.post("/api/v1/utilities/hash", json={"text": "devstation", "algorithm": "sha256"})
    assert h.status_code == 200
    assert len(h.json()["digest"]) == 64

    rx = client.post("/api/v1/utilities/regex", json={"pattern": r"(\w+)-(\d+)", "text": "item-42 item-99"})
    assert rx.status_code == 200
    assert rx.json()["count"] == 2
    assert rx.json()["matches"][0]["groups"] == ["item", "42"]

    hdr = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode().rstrip("=")
    pld = base64.urlsafe_b64encode(b'{"sub":"user123","role":"dev"}').decode().rstrip("=")
    jwt_res = client.post("/api/v1/utilities/jwt/decode", json={"token": f"{hdr}.{pld}.fakesig"})
    assert jwt_res.status_code == 200
    assert jwt_res.json()["payload"]["sub"] == "user123"
    assert jwt_res.json()["signature_verified"] is False
    assert "NOT been verified" in jwt_res.json()["security_notice"]
