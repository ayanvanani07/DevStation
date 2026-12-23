"""Least-privilege capability & permission registry mapped to implemented Phase 1-14 routes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class ScopeDefinition:
    scope: str
    label: str
    description: str
    risk_level: str  # read | write | high_risk


# Scopes strictly reflect actually implemented DevStation modules (Phases 1-3, 5-14).
IMPLEMENTED_SCOPES: Dict[str, ScopeDefinition] = {
    "system.read": ScopeDefinition(
        scope="system.read",
        label="System & Environment Read",
        description="Read agent health, version, system resources, diagnostics, and installed dev tool availability.",
        risk_level="read",
    ),
    "monitoring.read": ScopeDefinition(
        scope="monitoring.read",
        label="Monitoring & Activity Read",
        description="View monitoring dashboards, Docker telemetry, unified activity logs, and active alerts.",
        risk_level="read",
    ),
    "monitoring.manage": ScopeDefinition(
        scope="monitoring.manage",
        label="Monitoring & Alert Controls",
        description="Evaluate alerts, acknowledge/resolve warnings, update thresholds, and prune logs.",
        risk_level="write",
    ),
    "processes.read": ScopeDefinition(
        scope="processes.read",
        label="Process Inspection",
        description="Inspect active OS and development processes with sanitized command summaries.",
        risk_level="read",
    ),
    "processes.manage": ScopeDefinition(
        scope="processes.manage",
        label="Stop DevStation Processes",
        description="Terminate subprocesses directly owned by DevStation (never OS or unrelated apps).",
        risk_level="high_risk",
    ),
    "projects.read": ScopeDefinition(
        scope="projects.read",
        label="Projects & Workspaces Read",
        description="List registered DevStation projects, workspaces, technology scans, and safe structure trees.",
        risk_level="read",
    ),
    "projects.manage": ScopeDefinition(
        scope="projects.manage",
        label="Projects & Workspaces Write",
        description="Register, inspect, update, and organize DevStation projects and workspaces.",
        risk_level="write",
    ),
    "git.read": ScopeDefinition(
        scope="git.read",
        label="Git Read",
        description="Inspect registered Git repositories, diffs, commits, branches, remotes, and tags.",
        risk_level="read",
    ),
    "git.write": ScopeDefinition(
        scope="git.write",
        label="Git Write",
        description="Stage, unstage, commit, switch/create branches, fetch, pull, push, and manage tags.",
        risk_level="high_risk",
    ),
    "api.execute": ScopeDefinition(
        scope="api.execute",
        label="API Workbench",
        description="View collections/environments and execute HTTP requests within remote-web SSRF safeguards.",
        risk_level="write",
    ),
    "databases.read": ScopeDefinition(
        scope="databases.read",
        label="Database Schema & Read Queries",
        description="Browse database profiles, schemas, tables, saved queries, and history.",
        risk_level="read",
    ),
    "databases.write": ScopeDefinition(
        scope="databases.write",
        label="Database Connections & SQL Execution",
        description="Create/edit database connections, run SQL queries, and modify saved queries.",
        risk_level="high_risk",
    ),
    "docker.read": ScopeDefinition(
        scope="docker.read",
        label="Docker Read",
        description="Inspect Docker Engine status, containers, logs, stats, images, volumes, networks, and Compose.",
        risk_level="read",
    ),
    "docker.manage": ScopeDefinition(
        scope="docker.manage",
        label="Docker & Compose Control",
        description="Start/stop/exec containers, pull/remove images/volumes/networks, and run Compose commands.",
        risk_level="high_risk",
    ),
    "quality.execute": ScopeDefinition(
        scope="quality.execute",
        label="Testing & Code Quality",
        description="Scan project tools, run test suites, view coverage, run linters/typechecks, and format files.",
        risk_level="high_risk",
    ),
    "hosting.read": ScopeDefinition(
        scope="hosting.read",
        label="Hosting & Deployments Read",
        description="View connected hosting accounts, hosted projects, deployment logs, and configurations.",
        risk_level="read",
    ),
    "hosting.deploy": ScopeDefinition(
        scope="hosting.deploy",
        label="Hosting Deployments & Env Vars",
        description="Connect providers, trigger/cancel deployments, and manage remote environment variables.",
        risk_level="high_risk",
    ),
    "docs.read": ScopeDefinition(
        scope="docs.read",
        label="Documentation & Utilities Read",
        description="Browse project docs, OpenAPI views, saved code snippets, and local developer utilities.",
        risk_level="read",
    ),
    "docs.write": ScopeDefinition(
        scope="docs.write",
        label="Documentation & Snippets Write",
        description="Create, edit, generate docs inside project roots, and manage saved snippets.",
        risk_level="write",
    ),
    "automation.read": ScopeDefinition(
        scope="automation.read",
        label="Automation Read",
        description="View workflows, templates, triggers, execution logs, and approval queues.",
        risk_level="read",
    ),
    "automation.execute": ScopeDefinition(
        scope="automation.execute",
        label="Automation Run & Approve",
        description="Execute, retry, cancel, dry-run, and approve or reject gated automation runs.",
        risk_level="high_risk",
    ),
    "automation.manage": ScopeDefinition(
        scope="automation.manage",
        label="Automation Builder & Triggers",
        description="Create, edit, duplicate, delete workflows and enable/disable triggers.",
        risk_level="high_risk",
    ),
    "terminal.read": ScopeDefinition(
        scope="terminal.read",
        label="Terminal Workspace Read",
        description="Inspect available shells, terminal sessions, profiles, presets, and redacted history.",
        risk_level="read",
    ),
    "terminal.execute": ScopeDefinition(
        scope="terminal.execute",
        label="Interactive Terminal Control",
        description="Open interactive terminal sessions, stream PTY input/output, interrupt processes, and manage profiles.",
        risk_level="high_risk",
    ),
    "servers.read": ScopeDefinition(
        scope="servers.read",
        label="Local Servers & Health Read",
        description="Inspect registered local servers, server groups, health check status, and logs.",
        risk_level="read",
    ),
    "servers.manage": ScopeDefinition(
        scope="servers.manage",
        label="Local Server Lifecycle Control",
        description="Register, start, stop, restart local servers and execute ordered server groups.",
        risk_level="high_risk",
    ),
    "ports.read": ScopeDefinition(
        scope="ports.read",
        label="Listening Ports & Conflicts",
        description="Inspect active listening TCP/UDP ports and diagnose port conflicts.",
        risk_level="read",
    ),
    "ai.read": ScopeDefinition(
        scope="ai.read",
        label="AI Assistant Read",
        description="View AI conversations, discovered models, context previews, and usage stats.",
        risk_level="read",
    ),
    "ai.chat": ScopeDefinition(
        scope="ai.chat",
        label="AI Assistant Chat",
        description="Create AI conversations and stream/send prompts using configured providers.",
        risk_level="write",
    ),
    "ai.execute": ScopeDefinition(
        scope="ai.execute",
        label="AI Tool & Edit Proposals",
        description="Invoke read-only DevStation AI tools and propose side-effect edits for approval.",
        risk_level="write",
    ),
    "ai.manage": ScopeDefinition(
        scope="ai.manage",
        label="AI Providers, Approvals & Settings",
        description="Configure AI API keys/providers, privacy settings, and approve/reject pending AI actions.",
        risk_level="high_risk",
    ),
}

DEFAULT_SAFE_WEB_SCOPES: List[str] = [
    "system.read",
    "monitoring.read",
    "projects.read",
    "git.read",
    "docker.read",
    "hosting.read",
    "docs.read",
    "automation.read",
]

UNAUTHENTICATED_ENDPOINTS = {
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/version"),
    ("POST", "/api/v1/pairing/request"),
    ("POST", "/api/v1/pairing/exchange"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/security/scopes"),
}


def validate_requested_scopes(scopes: List[str]) -> List[str]:
    """Return canonical implemented scopes, rejecting unknown or unsupported names."""
    cleaned: List[str] = []
    for raw in scopes:
        name = str(raw or "").strip()
        if name not in IMPLEMENTED_SCOPES:
            raise ValueError(f"Unsupported or unimplemented permission scope: '{name}'.")
        if name not in cleaned:
            cleaned.append(name)
    return cleaned


def resolve_required_policy(method: str, path: str) -> Tuple[bool, Optional[str], bool]:
    """
    Determine (allow_anonymous, required_scope, desktop_only) for a request path and HTTP method.
    Fails closed for any unknown /api/v1 route.
    """
    upper_method = method.upper()
    norm_path = path.rstrip("/") or "/"

    if upper_method == "OPTIONS" or not norm_path.startswith("/api/v1"):
        return True, None, False

    if (upper_method, norm_path) in UNAUTHENTICATED_ENDPOINTS:
        return True, None, False
    if upper_method == "GET" and norm_path.startswith("/api/v1/pairing/status/"):
        return True, None, False

    # Desktop-only administrative & local-OS privilege endpoints
    if norm_path.startswith("/api/v1/pairing/initiate") or norm_path.startswith("/api/v1/pairing/pending") or norm_path.startswith("/api/v1/pairing/approve") or norm_path.startswith("/api/v1/pairing/reject"):
        return False, None, True
    if norm_path.startswith("/api/v1/security/devices") or norm_path.startswith("/api/v1/security/network"):
        return False, None, True
    if norm_path.startswith("/api/v1/system/backups"):
        # Read-only status/listing can be checked only on desktop; restore/create strictly desktop-only
        return False, None, True
    if norm_path.startswith("/api/v1/system/updates/channel") and upper_method not in {"GET", "HEAD"}:
        return False, None, True
    if norm_path.endswith("/open-folder") or norm_path.endswith("/open-editor"):
        return False, None, True

    # Auth self-session inspection / logout requires authenticated caller (desktop or paired web)
    if norm_path.startswith("/api/v1/auth/session"):
        return False, None, False

    if (
        norm_path.startswith("/api/v1/system/diagnostics")
        or norm_path.startswith("/api/v1/system/updates")
        or norm_path in {
            "/api/v1/system/platform",
            "/api/v1/system/adapters",
            "/api/v1/system/capabilities",
            "/api/v1/system/version",
            "/api/v1/system/compatibility",
            "/api/v1/system/release-notes",
        }
    ):
        return False, "system.read", False

    if norm_path.startswith("/api/v1/environment"):
        return False, "system.read", False

    if norm_path.startswith("/api/v1/monitoring/processes"):
        if upper_method in {"POST", "DELETE", "PUT", "PATCH"}:
            return False, "processes.manage", False
        return False, "processes.read", False

    if norm_path.startswith("/api/v1/monitoring/alerts") or norm_path.startswith("/api/v1/monitoring/preferences") or norm_path.startswith("/api/v1/monitoring/retention"):
        if upper_method in {"POST", "PUT", "PATCH", "DELETE"}:
            return False, "monitoring.manage", False
        return False, "monitoring.read", False

    if norm_path.startswith("/api/v1/monitoring/system") or norm_path.startswith("/api/v1/monitoring/health"):
        if upper_method == "POST":
            return False, "monitoring.manage", False
        return False, "system.read", False

    if norm_path.startswith("/api/v1/monitoring"):
        return False, "monitoring.read", False

    if norm_path.startswith("/api/v1/projects") or norm_path.startswith("/api/v1/workspaces"):
        return False, ("projects.read" if upper_method in {"GET", "HEAD"} else "projects.manage"), False

    if norm_path.startswith("/api/v1/git"):
        return False, ("git.read" if upper_method in {"GET", "HEAD"} else "git.write"), False

    if norm_path.startswith("/api/v1/api-workbench"):
        return False, "api.execute", False

    if norm_path.startswith("/api/v1/databases"):
        return False, ("databases.read" if upper_method in {"GET", "HEAD"} else "databases.write"), False

    if norm_path.startswith("/api/v1/docker"):
        return False, ("docker.read" if upper_method in {"GET", "HEAD"} else "docker.manage"), False

    if norm_path.startswith("/api/v1/quality"):
        return False, "quality.execute", False

    if norm_path.startswith("/api/v1/hosting"):
        return False, ("hosting.read" if upper_method in {"GET", "HEAD"} else "hosting.deploy"), False

    if norm_path.startswith("/api/v1/documentation") or norm_path.startswith("/api/v1/snippets") or norm_path.startswith("/api/v1/utilities"):
        if norm_path.endswith("/preview") or norm_path.endswith("/search") or norm_path.startswith("/api/v1/utilities"):
            return False, "docs.read", False
        return False, ("docs.read" if upper_method in {"GET", "HEAD"} else "docs.write"), False

    if norm_path.startswith("/api/v1/automation"):
        if upper_method in {"GET", "HEAD"}:
            return False, "automation.read", False
        if (
            norm_path.endswith("/execute")
            or norm_path.endswith("/dry-run")
            or norm_path.endswith("/validate")
            or norm_path.endswith("/cancel")
            or norm_path.endswith("/retry")
            or "/approvals/" in norm_path
            or norm_path.endswith("/events/emit")
        ):
            return False, "automation.execute", False
        return False, "automation.manage", False

    if norm_path.startswith("/api/v1/terminal"):
        return False, ("terminal.read" if upper_method in {"GET", "HEAD"} else "terminal.execute"), False

    if norm_path.startswith("/api/v1/servers") or norm_path.startswith("/api/v1/server-groups"):
        return False, ("servers.read" if upper_method in {"GET", "HEAD"} else "servers.manage"), False

    if norm_path.startswith("/api/v1/ports"):
        return False, "ports.read", False

    if norm_path.startswith("/api/v1/processes"):
        return False, ("processes.read" if upper_method in {"GET", "HEAD"} else "processes.manage"), False

    if norm_path.startswith("/api/v1/ai"):
        if (
            norm_path.startswith("/api/v1/ai/providers")
            or norm_path.startswith("/api/v1/ai/settings")
            or norm_path.startswith("/api/v1/ai/permissions")
            or norm_path.startswith("/api/v1/ai/browser/permissions")
            or norm_path.startswith("/api/v1/ai/integrations")
            or norm_path.startswith("/api/v1/ai/memory")
            or norm_path.startswith("/api/v1/ai/models/")
            or norm_path.startswith("/api/v1/ai/usage/prune")
            or "/approvals/" in norm_path
        ) and upper_method not in {"GET", "HEAD"}:
            return False, "ai.manage", False
        if (
            norm_path.startswith("/api/v1/ai/tools")
            or norm_path.startswith("/api/v1/ai/edits")
            or norm_path.startswith("/api/v1/ai/tasks")
            or norm_path.startswith("/api/v1/ai/browser")
            or norm_path.startswith("/api/v1/ai/context/index")
        ):
            return False, ("ai.read" if upper_method in {"GET", "HEAD"} else "ai.execute"), False
        if norm_path.startswith("/api/v1/ai/conversations") and upper_method not in {"GET", "HEAD"}:
            return False, "ai.chat", False
        return False, "ai.read", False

    # Fail closed on unrecognized API paths
    return False, "system.read", True
