"""Shared base implementation for OS-specific platform adapters."""

from __future__ import annotations

import os
import platform
import shutil
from datetime import datetime, timezone
from typing import Dict, Optional

from src.system.contracts import (
    CapabilityAssessment,
    CapabilityDeclaration,
    CapabilityState,
    PlatformAdapter,
    PlatformFamily,
)


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def check_cli_tool(candidates: list[str]) -> Optional[str]:
    """Return resolved executable path if any CLI candidate is available on PATH."""
    for name in candidates:
        found = shutil.which(name)
        if found:
            return found
    return None


class BasePlatformAdapter(PlatformAdapter):
    """Provides uniform cross-platform capability evaluation helpers with OS overrides."""

    def _now(self) -> str:
        return utc_now_iso()

    def _make_assessment(
        self,
        decl: CapabilityDeclaration,
        *,
        state: CapabilityState,
        reason: str,
        backend: Optional[str] = None,
        remediation: Optional[str] = None,
    ) -> CapabilityAssessment:
        return CapabilityAssessment(
            capability_id=decl.capability_id,
            display_name=decl.display_name,
            category=decl.category,
            module_owner=decl.module_owner,
            state=state,
            supported_platforms=list(decl.supported_platforms),
            permission_category=decl.permission_category,
            available=state in {CapabilityState.SUPPORTED, CapabilityState.DEGRADED},
            degraded=state == CapabilityState.DEGRADED,
            reason=reason,
            implementation_backend=backend,
            fallback_strategy=decl.fallback_strategy,
            remediation=remediation,
            requires_desktop_client=decl.requires_desktop_client,
            checked_at=self._now(),
        )

    def _assess_shared_capability(
        self,
        decl: CapabilityDeclaration,
        *,
        is_desktop_client: bool,
    ) -> Optional[CapabilityAssessment]:
        """Evaluate capabilities shared across desktop platforms cleanly without duplication."""
        cid = decl.capability_id

        if decl.requires_desktop_client and not is_desktop_client:
            return self._make_assessment(
                decl,
                state=CapabilityState.DISABLED_BY_POLICY,
                reason="Restricted to DevStation Desktop client for host safety.",
                backend="desktop-only-policy",
                remediation="Run this action directly from the DevStation Desktop app.",
            )

        if self.platform_family not in decl.supported_platforms:
            return self._make_assessment(
                decl,
                state=CapabilityState.UNSUPPORTED_PLATFORM,
                reason=f"Capability '{decl.display_name}' is not declared for {self.platform_family.value}.",
            )

        if cid in {"core.agent", "filesystem.safe_browsing", "monitoring.psutil", "database.engines", "hosting.providers"}:
            return self._make_assessment(
                decl,
                state=CapabilityState.SUPPORTED,
                reason=f"Cross-platform Python service active on {self.platform_family.value} ({platform.python_version()}).",
                backend="python-cross-platform",
            )

        if cid == "environment.toolchains":
            return self._make_assessment(
                decl,
                state=CapabilityState.SUPPORTED,
                reason="PATH and runtime toolchain discovery is active.",
                backend="environment-detector-registry",
            )

        if cid == "git.cli":
            git_exe = check_cli_tool(["git", "git.exe"] if self.platform_family == PlatformFamily.WINDOWS else ["git"])
            if git_exe:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Git executable available at {git_exe}.",
                    backend=git_exe,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="Git executable was not found on PATH.",
                remediation="Install Git CLI and ensure `git` is available on PATH.",
            )

        if cid == "docker.engine":
            docker_exe = check_cli_tool(["docker", "docker.exe"] if self.platform_family == PlatformFamily.WINDOWS else ["docker"])
            if docker_exe:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Docker CLI detected at {docker_exe}. Daemon readiness depends on active Docker service.",
                    backend=docker_exe,
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="Docker CLI was not detected on PATH.",
                remediation="Install Docker Desktop or Docker Engine.",
            )

        if cid == "quality.runners":
            py_or_node = check_cli_tool(["pytest", "python", "node", "npm"])
            if py_or_node:
                return self._make_assessment(
                    decl,
                    state=CapabilityState.SUPPORTED,
                    reason=f"Test and lint runners available ({os.path.basename(py_or_node)} detected).",
                    backend="quality-subprocess-runner",
                )
            return self._make_assessment(
                decl,
                state=CapabilityState.REQUIRES_DEPENDENCY,
                reason="No project test runner CLI detected on PATH.",
                remediation="Install project toolchain (Python/pytest or Node.js/npm).",
            )

        return None

    def assess_capability(
        self,
        declaration: CapabilityDeclaration,
        *,
        is_desktop_client: bool = True,
    ) -> CapabilityAssessment:
        shared = self._assess_shared_capability(declaration, is_desktop_client=is_desktop_client)
        if shared is not None:
            return shared
        custom = self._assess_os_capability(declaration, is_desktop_client=is_desktop_client)
        if custom is not None:
            return custom
        return self._make_assessment(
            declaration,
            state=CapabilityState.UNKNOWN,
            reason=f"No OS assessment rule registered for '{declaration.capability_id}'.",
        )

    def _assess_os_capability(
        self,
        declaration: CapabilityDeclaration,
        *,
        is_desktop_client: bool,
    ) -> Optional[CapabilityAssessment]:
        return None
