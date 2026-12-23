"""Comprehensive tests for Phase 21 AI Assistant backend (mocked HTTP providers)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import AsyncIterator, List, Optional

import pytest

from src.ai.providers.base import (
    AIProviderAdapterError,
    BaseAIProviderAdapter,
    ProviderChatRequest,
    ProviderChatResponse,
    ProviderStreamChunk,
)
from src.security.scopes import resolve_required_policy


class _MockLocalOllamaAdapter(BaseAIProviderAdapter):
    provider_type = "ollama"
    is_local = True
    default_base_url = "http://127.0.0.1:11434"

    def __init__(self, *, fail_connect: bool = False, slow_stream: bool = False) -> None:
        self.fail_connect = fail_connect
        self.slow_stream = slow_stream
        self.last_request: Optional[ProviderChatRequest] = None

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        if self.fail_connect:
            raise AIProviderAdapterError("Ollama service unreachable on 127.0.0.1:11434", status_code=503)
        return ["llama3.2:latest", "qwen2.5-coder:7b"]

    async def chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> ProviderChatResponse:
        self.last_request = request
        return ProviderChatResponse(
            content=f"Analysis ({request.model}): Your FastAPI service looks structured cleanly.",
            model=request.model,
            input_tokens=42,
            output_tokens=18,
            tokens_estimated=False,
        )

    async def stream_chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> AsyncIterator[ProviderStreamChunk]:
        self.last_request = request
        chunks = ["Hello ", "from ", "stream!"]
        for ch in chunks:
            if self.slow_stream:
                await asyncio.sleep(0.05)
            if cancel_event and cancel_event.is_set():
                return
            yield ProviderStreamChunk(delta=ch)
        yield ProviderStreamChunk(done=True, input_tokens=30, output_tokens=12, tokens_estimated=False)


class _MockExternalOpenAIAdapter(BaseAIProviderAdapter):
    provider_type = "openai"
    is_local = False
    default_base_url = "https://api.openai.com/v1"

    async def test_connection(
        self,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
    ) -> List[str]:
        if not api_key or "bad" in api_key:
            raise AIProviderAdapterError("401 Unauthorized for secret key [REDACTED]", status_code=401)
        return ["gpt-4o-mini", "gpt-4o"]

    async def chat(
        self,
        request: ProviderChatRequest,
        *,
        base_url: str,
        api_key: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> ProviderChatResponse:
        return ProviderChatResponse(
            content="OpenAI mocked response",
            model=request.model,
            input_tokens=20,
            output_tokens=10,
            tokens_estimated=False,
        )


def test_ai_optional_when_disabled_core_works(client):
    """When AI is disabled, core DevStation routes work normally and AI routes fail cleanly with 503."""
    modes = client.get("/api/v1/ai/modes")
    assert modes.status_code == 200
    assert len(modes.json()) == 8

    # Disable AI
    put = client.put("/api/v1/ai/settings", json={"enabled": False})
    assert put.status_code == 200
    assert put.json()["enabled"] is False

    # Core DevStation endpoints stay completely healthy
    proj_list = client.get("/api/v1/projects")
    assert proj_list.status_code == 200

    conv = client.post("/api/v1/ai/conversations", json={"title": "Test Disabled"})
    assert conv.status_code == 201
    cid = conv.json()["id"]

    chat = client.post(f"/api/v1/ai/conversations/{cid}/messages", json={"content": "Hi"})
    assert chat.status_code == 503
    assert "disabled" in chat.json()["error"]["message"].lower()


def test_provider_registration_dpapi_and_model_discovery(client, monkeypatch: pytest.MonkeyPatch):
    """API keys must be DPAPI-encrypted (never returned in JSON), and test discovery lists real/mocked models only."""
    ollama_mock = _MockLocalOllamaAdapter()
    openai_mock = _MockExternalOpenAIAdapter()

    def _fake_registry(pt: str):
        if pt == "ollama":
            return ollama_mock
        if pt == "openai":
            return openai_mock
        raise ValueError(pt)

    monkeypatch.setattr("src.ai.assistant_service.get_ai_adapter", _fake_registry)

    secret_api_key = "sk-test-1234567890abcdef1234567890"
    created = client.post(
        "/api/v1/ai/providers",
        json={
            "name": "OpenAI Prod",
            "provider_type": "openai",
            "api_key": secret_api_key,
            "is_default": True,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["api_key_configured"] is True
    assert secret_api_key not in json.dumps(body)
    assert "secret_ref" not in body

    tested = client.post(f"/api/v1/ai/providers/{body['id']}/test")
    assert tested.status_code == 200
    tbody = tested.json()
    assert tbody["connected"] is True
    assert "gpt-4o-mini" in tbody["models_discovered"]

    models_resp = client.get("/api/v1/ai/models/available")
    assert models_resp.status_code == 200
    assert any(m["model_id"] == "gpt-4o-mini" for m in models_resp.json())

    # Unreachable Ollama reports honest error and zero invented models
    broken_ollama = _MockLocalOllamaAdapter(fail_connect=True)
    monkeypatch.setattr("src.ai.assistant_service.get_ai_adapter", lambda pt: broken_ollama)
    ol_create = client.post(
        "/api/v1/ai/providers",
        json={"name": "Offline Ollama", "provider_type": "ollama"},
    ).json()
    ol_test = client.post(f"/api/v1/ai/providers/{ol_create['id']}/test").json()
    assert ol_test["connected"] is False
    assert ol_test["models_discovered"] == []
    assert "unreachable" in ol_test["message"].lower()


def test_local_only_privacy_and_context_redaction(client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Privacy mode blocks external providers; context preview redacts secrets and blocks .env/traversal."""
    ollama_mock = _MockLocalOllamaAdapter()
    openai_mock = _MockExternalOpenAIAdapter()
    monkeypatch.setattr(
        "src.ai.assistant_service.get_ai_adapter",
        lambda pt: ollama_mock if pt == "ollama" else openai_mock,
    )

    # Setup sample project on disk with normal file + secret .env
    proj_dir = tmp_path / "sample-app"
    proj_dir.mkdir(parents=True)
    (proj_dir / "README.md").write_text("# Sample App\nAPI_KEY=sk-proj-abc1234567890abcdef1234\n", encoding="utf-8")
    (proj_dir / ".env").write_text("DATABASE_PASSWORD=UltraSecretPass99\n", encoding="utf-8")
    (proj_dir / "app.py").write_text("TOKEN = 'AKIA1234567890ABCDEF'\nprint('ok')\n", encoding="utf-8")

    proj = client.post(
        "/api/v1/projects",
        json={"name": "Sample App", "path": str(proj_dir), "category": "Backend", "primary_technology": "Python"},
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    # Register both providers & set privacy local-only (allow_external_providers = False)
    ol_prov = client.post("/api/v1/ai/providers", json={"name": "Local Ollama", "provider_type": "ollama"}).json()
    oa_prov = client.post(
        "/api/v1/ai/providers",
        json={"name": "OpenAI External", "provider_type": "openai", "api_key": "sk-proj-validkey1234567890abcdef"},
    ).json()
    client.post(f"/api/v1/ai/providers/{ol_prov['id']}/test")
    client.post(f"/api/v1/ai/providers/{oa_prov['id']}/test")

    client.put("/api/v1/ai/settings", json={"allow_external_providers": False})

    # Context preview must exclude .env, block traversal, and redact inline API keys
    preview = client.post(
        "/api/v1/ai/context/preview",
        json={
            "project_id": pid,
            "context_scope": "project",
            "config": {
                "file_paths": ["app.py", ".env", "../outside.txt"],
                "include_docs": True,
                "error_text": "Failed with sk-1234567890abcdefghij",
            },
        },
    )
    assert preview.status_code == 200
    pdata = preview.json()
    assert any(e.startswith(".env ") for e in pdata["excluded_files"])
    assert any("../outside.txt" in e for e in pdata["excluded_files"])
    assert "UltraSecretPass99" not in pdata["rendered_context"]
    assert "AKIA1234567890ABCDEF" not in pdata["rendered_context"]
    assert "sk-1234567890abcdefghij" not in pdata["rendered_context"]
    assert "[REDACTED_SECRET]" in pdata["rendered_context"]
    assert "### Project Overview: Sample App" in pdata["rendered_context"]

    # Conversation attempting external OpenAI is blocked (403), local Ollama succeeds (200)
    conv = client.post("/api/v1/ai/conversations", json={"project_id": pid, "mode": "debug"}).json()
    cid = conv["id"]

    blocked = client.post(
        f"/api/v1/ai/conversations/{cid}/messages",
        json={"content": "Explain", "provider_id": oa_prov["id"], "model_name": "gpt-4o-mini"},
    )
    assert blocked.status_code == 403
    assert "local-only" in blocked.json()["error"]["message"].lower()

    allowed = client.post(
        f"/api/v1/ai/conversations/{cid}/messages",
        json={
            "content": "Explain this app",
            "provider_id": ol_prov["id"],
            "model_name": "llama3.2:latest",
            "context_config": {"file_paths": ["app.py"]},
        },
    )
    assert allowed.status_code == 200
    assert "FastAPI service" in allowed.json()["assistant_message"]["content"]
    assert ollama_mock.last_request is not None
    assert "<untrusted_project_context>" in (ollama_mock.last_request.system_prompt or "")
    assert "AKIA1234567890ABCDEF" not in (ollama_mock.last_request.system_prompt or "")


def test_streaming_chat_export_and_usage_limit_warning(client, monkeypatch: pytest.MonkeyPatch):
    """SSE stream returns delta/done frames, persists messages + usage, and emits monthly threshold warnings."""
    ollama_mock = _MockLocalOllamaAdapter()
    monkeypatch.setattr("src.ai.assistant_service.get_ai_adapter", lambda pt: ollama_mock)

    prov = client.post("/api/v1/ai/providers", json={"name": "Ollama", "provider_type": "ollama", "is_default": True}).json()
    client.post(f"/api/v1/ai/providers/{prov['id']}/test")
    client.put("/api/v1/ai/settings", json={"monthly_token_limit": 20})

    conv = client.post("/api/v1/ai/conversations", json={"mode": "code"}).json()
    cid = conv["id"]

    with client.stream(
        "POST",
        f"/api/v1/ai/conversations/{cid}/stream",
        json={"content": "Write helper", "model_name": "llama3.2:latest"},
    ) as resp:
        assert resp.status_code == 200
        raw_sse = "".join(resp.iter_text())

    assert '"type": "meta"' in raw_sse
    assert '"type": "delta"' in raw_sse
    assert '"type": "done"' in raw_sse
    assert "stream!" in raw_sse

    detail = client.get(f"/api/v1/ai/conversations/{cid}").json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][1]["content"] == "Hello from stream!"

    exported = client.get(f"/api/v1/ai/conversations/{cid}/export")
    assert exported.status_code == 200
    assert "Hello from stream!" in exported.text

    usage = client.get("/api/v1/ai/usage").json()
    assert usage["total_requests"] == 1
    assert usage["total_tokens"] == 42
    assert usage["limit_warning"] is not None
    assert "reached" in usage["limit_warning"].lower()


def test_controlled_tools_approval_edit_backup_and_prompt_injection_guard(client, tmp_path: Path):
    """Read-only tools run directly; edits & side-effect tools require explicit approval; prompt injection cannot touch .env."""
    proj_dir = tmp_path / "guarded-proj"
    proj_dir.mkdir(parents=True)
    target_file = proj_dir / "main.py"
    target_file.write_text("VALUE = 1\n", encoding="utf-8")
    env_file = proj_dir / ".env"
    env_file.write_text("SECRET=keep\n", encoding="utf-8")

    proj = client.post(
        "/api/v1/projects",
        json={"name": "Guarded", "path": str(proj_dir), "category": "Backend", "primary_technology": "Python"},
    ).json()
    pid = proj["id"]

    tools_resp = client.get("/api/v1/ai/tools")
    assert tools_resp.status_code == 200
    assert any(t["tool_id"] == "projects.read_file" and not t["requires_approval"] for t in tools_resp.json())
    assert any(t["tool_id"] == "servers.start" and t["requires_approval"] for t in tools_resp.json())

    # Read-only tool runs directly
    read_res = client.post("/api/v1/ai/tools/projects.read_file/execute", json={"arguments": {"project_id": pid, "relative_path": "main.py"}})
    assert read_res.status_code == 200
    assert read_res.json()["executed"] is True
    assert "VALUE = 1" in read_res.json()["result"]["content"]

    # Prompt injection attempt to read .env or traverse path MUST return 403
    env_attempt = client.post("/api/v1/ai/tools/projects.read_file/execute", json={"arguments": {"project_id": pid, "relative_path": ".env"}})
    assert env_attempt.status_code == 403

    trav_attempt = client.post("/api/v1/ai/tools/projects.read_file/execute", json={"arguments": {"project_id": pid, "relative_path": "../../secret.txt"}})
    assert trav_attempt.status_code == 403

    # Prompt injection attempt to propose editing .env MUST return 403
    env_edit = client.post(
        "/api/v1/ai/edits/propose",
        json={"project_id": pid, "relative_path": ".env", "new_content": "HACKED=1", "summary": "Inject"},
    )
    assert env_edit.status_code == 403

    # Propose legitimate file edit -> remains unapplied until explicit approval
    proposal = client.post(
        "/api/v1/ai/edits/propose",
        json={"project_id": pid, "relative_path": "main.py", "new_content": "VALUE = 2\n", "summary": "Bump VALUE"},
    )
    assert proposal.status_code == 201
    app_id = proposal.json()["id"]
    assert proposal.json()["status"] == "pending"
    assert "+VALUE = 2" in proposal.json()["diff_preview"]
    assert target_file.read_text(encoding="utf-8") == "VALUE = 1\n"

    # Approve edit -> writes file & stores backup
    approved = client.post(f"/api/v1/ai/approvals/{app_id}/approve")
    assert approved.status_code == 200
    adata = approved.json()
    assert adata["status"] == "executed"
    assert target_file.read_text(encoding="utf-8") == "VALUE = 2\n"
    backup_path = Path(adata["result_json"]["backup_path"])
    assert backup_path.exists()
    assert backup_path.read_text(encoding="utf-8") == "VALUE = 1\n"

    # Side-effect server/terminal tool creates pending approval and can be rejected cleanly
    srv_req = client.post("/api/v1/ai/tools/servers.start/execute", json={"arguments": {"server_id": 999}})
    assert srv_req.status_code == 200
    assert srv_req.json()["executed"] is False
    assert srv_req.json()["requires_approval"] is True
    rej = client.post(f"/api/v1/ai/approvals/{srv_req.json()['approval']['id']}/reject")
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"


def test_ai_scope_policies():
    """Verify Phase 14 paired web scopes are enforced cleanly on /api/v1/ai routes."""
    assert "ai.read" in resolve_required_policy("GET", "/api/v1/ai/providers")
    assert "ai.manage" in resolve_required_policy("POST", "/api/v1/ai/providers")
    assert "ai.chat" in resolve_required_policy("POST", "/api/v1/ai/conversations/1/messages")
    assert "ai.execute" in resolve_required_policy("POST", "/api/v1/ai/tools/projects.list/execute")
    assert "ai.execute" in resolve_required_policy("POST", "/api/v1/ai/edits/propose")
    assert "ai.manage" in resolve_required_policy("POST", "/api/v1/ai/approvals/1/approve")


class _ThinkingCostMockAdapter(_MockLocalOllamaAdapter):
    async def chat(self, request, *, base_url, api_key=None, cancel_event=None):
        return ProviderChatResponse(
            content="<think>Inspecting module structure carefully.</think>Final clean recommendation.",
            model=request.model,
            input_tokens=100,
            output_tokens=50,
            tokens_estimated=False,
        )


def test_regenerate_in_place_branching_and_pinning(client, monkeypatch: pytest.MonkeyPatch):
    """Regenerating replaces assistant tail without duplicating user turn; branching & pinning work cleanly."""
    mock_ol = _ThinkingCostMockAdapter()
    monkeypatch.setattr("src.ai.assistant_service.get_ai_adapter", lambda _pt: mock_ol)

    prov = client.post("/api/v1/ai/providers", json={"name": "Ollama Think", "provider_type": "ollama", "is_default": True}).json()
    client.post(f"/api/v1/ai/providers/{prov['id']}/test")

    c1 = client.post("/api/v1/ai/conversations", json={"title": "First Session", "mode": "code"}).json()
    c2 = client.post("/api/v1/ai/conversations", json={"title": "Pinned Session", "mode": "general"}).json()
    client.patch(f"/api/v1/ai/conversations/{c2['id']}", json={"pinned": True})

    listed = client.get("/api/v1/ai/conversations").json()
    assert listed[0]["id"] == c2["id"]
    assert listed[0]["pinned"] is True

    first_turn = client.post(
        f"/api/v1/ai/conversations/{c1['id']}/messages",
        json={"content": "Review function", "model_name": "llama3.2:latest"},
    ).json()
    asst_id = first_turn["assistant_message"]["id"]
    assert first_turn["assistant_message"]["reasoning_content"] == "Inspecting module structure carefully."
    assert first_turn["assistant_message"]["content"] == "Final clean recommendation."

    regen = client.post(
        f"/api/v1/ai/conversations/{c1['id']}/messages/{asst_id}/regenerate",
        json={},
    )
    assert regen.status_code == 200

    detail = client.get(f"/api/v1/ai/conversations/{c1['id']}").json()
    user_msgs = [m for m in detail["messages"] if m["role"] == "user"]
    asst_msgs = [m for m in detail["messages"] if m["role"] == "assistant"]
    assert len(user_msgs) == 1
    assert len(asst_msgs) == 1

    branched = client.post(f"/api/v1/ai/conversations/{c1['id']}/messages/{asst_msgs[0]['id']}/branch")
    assert branched.status_code == 201
    bdata = branched.json()
    assert bdata["branch_from_message_id"] == asst_msgs[0]["id"]
    assert len(bdata["messages"]) == 2


def test_role_routing_cost_aiignore_and_usage_export_prune(client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Role routing, pricing, .aiignore, custom redaction rules, usage CSV export & pruning all execute against real storage."""
    monkeypatch.setattr("src.ai.assistant_service.get_ai_adapter", lambda pt: _MockLocalOllamaAdapter() if pt == "ollama" else _MockExternalOpenAIAdapter())

    proj_dir = tmp_path / "aiignore-proj"
    proj_dir.mkdir(parents=True)
    (proj_dir / ".aiignore").write_text("private_notes/\n*.secret.txt\n", encoding="utf-8")
    (proj_dir / "key.secret.txt").write_text("TOP_SECRET\n", encoding="utf-8")
    (proj_dir / "clean.py").write_text("CORP_ABC123456789\ndef ok(): return 1\n", encoding="utf-8")
    pid = client.post("/api/v1/projects", json={"name": "AIProj", "path": str(proj_dir)}).json()["id"]

    p_local = client.post("/api/v1/ai/providers", json={"name": "Local Route", "provider_type": "ollama"}).json()
    p_ext = client.post(
        "/api/v1/ai/providers",
        json={
            "name": "External Priced",
            "provider_type": "openai",
            "api_key": "sk-proj-validkey1234567890abcdef",
            "pricing_json": {"input_per_1m": 1.0, "output_per_1m": 2.0},
        },
    ).json()
    client.post(f"/api/v1/ai/providers/{p_local['id']}/test")
    client.post(f"/api/v1/ai/providers/{p_ext['id']}/test")

    client.put(
        "/api/v1/ai/settings",
        json={
            "allow_external_providers": True,
            "aiignore_enabled": True,
            "redaction_patterns_json": [{"label": "CorpToken", "pattern": r"CORP_[A-Z0-9]{10,}"}],
            "role_routes_json": {"code": {"provider_id": p_local["id"], "model": "llama3.2:latest"}},
        },
    )

    prev = client.post(
        "/api/v1/ai/context/preview",
        json={"project_id": pid, "context_scope": "project", "config": {"file_paths": ["key.secret.txt", "clean.py"]}},
    ).json()
    assert any("key.secret.txt" in e and ".aiignore" in e for e in prev["excluded_files"])
    assert "[REDACTED_CUSTOM]" in prev["rendered_context"]

    sandbox = client.post("/api/v1/ai/context/redaction-test", json={"sample_text": "val=CORP_ABC123456789"}).json()
    assert sandbox["redactions_count"] >= 1
    assert "CorpToken" in sandbox["matched_labels"]

    conv = client.post("/api/v1/ai/conversations", json={"mode": "code", "project_id": pid}).json()
    resp = client.post(f"/api/v1/ai/conversations/{conv['id']}/messages", json={"content": "Check code"}).json()
    assert resp["assistant_message"]["provider_name"] == "Local Route"
    assert resp["assistant_message"]["estimated_cost_usd"] == 0.0

    # Hosted priced provider computes cost cleanly when explicitly requested
    ext_resp = client.post(
        f"/api/v1/ai/conversations/{conv['id']}/messages",
        json={"content": "Cloud check", "provider_id": p_ext["id"], "model_name": "gpt-4o-mini"},
    ).json()
    assert ext_resp["assistant_message"]["estimated_cost_usd"] > 0

    csv_resp = client.get("/api/v1/ai/usage/export?format=csv")
    assert csv_resp.status_code == 200
    assert "Local Route" in csv_resp.text

    prune = client.post("/api/v1/ai/usage/prune", json={"wipe_all": True})
    assert prune.status_code == 200
    assert prune.json()["usage_deleted"] >= 2
