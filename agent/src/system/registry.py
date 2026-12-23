"""Platform Adapter & Capability Registries for Universal System Intelligence."""

from __future__ import annotations

import platform
from typing import Dict, List, Optional

from src.system.adapters.linux_adapter import LinuxPlatformAdapter
from src.system.adapters.macos_adapter import MacOSPlatformAdapter
from src.system.adapters.windows_adapter import WindowsPlatformAdapter
from src.system.contracts import (
    AdapterMetadata,
    CapabilityAssessment,
    CapabilityDeclaration,
    PermissionCategory,
    PlatformAdapter,
    PlatformFamily,
)


class PlatformAdapterRegistry:
    """Maintains all OS platform adapters and resolves the active host adapter cleanly."""

    def __init__(self) -> None:
        self._adapters: Dict[PlatformFamily, PlatformAdapter] = {}

    def register(self, adapter: PlatformAdapter) -> None:
        self._adapters[adapter.platform_family] = adapter

    def get(self, family: PlatformFamily) -> Optional[PlatformAdapter]:
        return self._adapters.get(family)

    def resolve_active_adapter(self, system_name: Optional[str] = None) -> PlatformAdapter:
        target = system_name or platform.system()
        for adapter in self._adapters.values():
            if adapter.matches_host(target):
                return adapter
        # Deterministic fallback to Windows adapter if Windows was registered, else first adapter
        if PlatformFamily.WINDOWS in self._adapters:
            return self._adapters[PlatformFamily.WINDOWS]
        return next(iter(self._adapters.values()))

    def list_adapter_metadata(self, system_name: Optional[str] = None) -> List[AdapterMetadata]:
        active = self.resolve_active_adapter(system_name)
        return [
            adapter.metadata(active=(adapter.platform_family == active.platform_family))
            for adapter in self._adapters.values()
        ]


class CapabilityRegistry:
    """Central catalog of DevStation capabilities evaluated against active platform adapters."""

    def __init__(self) -> None:
        self._declarations: Dict[str, CapabilityDeclaration] = {}

    def register(self, decl: CapabilityDeclaration) -> None:
        self._declarations[decl.capability_id] = decl

    def list_declarations(self) -> List[CapabilityDeclaration]:
        return list(self._declarations.values())

    def evaluate_all(
        self,
        adapter: PlatformAdapter,
        *,
        is_desktop_client: bool = True,
    ) -> List[CapabilityAssessment]:
        return [
            adapter.assess_capability(decl, is_desktop_client=is_desktop_client)
            for decl in self._declarations.values()
        ]


_DEFAULT_PLATFORM_REGISTRY: Optional[PlatformAdapterRegistry] = None
_DEFAULT_CAPABILITY_REGISTRY: Optional[CapabilityRegistry] = None


def get_platform_adapter_registry() -> PlatformAdapterRegistry:
    global _DEFAULT_PLATFORM_REGISTRY
    if _DEFAULT_PLATFORM_REGISTRY is None:
        reg = PlatformAdapterRegistry()
        reg.register(WindowsPlatformAdapter())
        reg.register(MacOSPlatformAdapter())
        reg.register(LinuxPlatformAdapter())
        _DEFAULT_PLATFORM_REGISTRY = reg
    return _DEFAULT_PLATFORM_REGISTRY


def get_capability_registry() -> CapabilityRegistry:
    global _DEFAULT_CAPABILITY_REGISTRY
    if _DEFAULT_CAPABILITY_REGISTRY is None:
        reg = CapabilityRegistry()
        all_desktop = [PlatformFamily.WINDOWS, PlatformFamily.MACOS, PlatformFamily.LINUX]
        declarations = [
            CapabilityDeclaration(
                capability_id="core.agent",
                display_name="Core Agent & SQLite Storage",
                category="core",
                module_owner="agent",
                description="FastAPI local agent, SQLite WAL storage, and Alembic migrations.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.FILESYSTEM,
            ),
            CapabilityDeclaration(
                capability_id="filesystem.safe_browsing",
                display_name="Scoped Project Filesystem Inspection",
                category="filesystem",
                module_owner="projects",
                description="Path-guarded project discovery and read-only source inspection.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.FILESYSTEM,
            ),
            CapabilityDeclaration(
                capability_id="terminal.interactive_pty",
                display_name="Interactive PTY Terminal Sessions",
                category="terminal",
                module_owner="terminal",
                description="ConPTY on Windows and POSIX pty/termios on macOS/Linux (piped fallback when unavailable).",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.PROCESS_CONTROL,
                fallback_strategy="piped-subprocess",
            ),
            CapabilityDeclaration(
                capability_id="terminal.shell_discovery",
                display_name="OS Shell Discovery",
                category="terminal",
                module_owner="terminal",
                description="Discover native OS shells (CMD/PowerShell/pwsh/WSL on Windows; zsh/bash/fish on POSIX).",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.PROCESS_CONTROL,
            ),
            CapabilityDeclaration(
                capability_id="secrets.os_vault",
                display_name="OS Native Credential Vault",
                category="security",
                module_owner="security",
                description="Encrypt API secrets, database passwords, and signing keys via OS-native protection.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.CREDENTIAL_VAULT,
                fallback_strategy="explicit-degraded-notice",
            ),
            CapabilityDeclaration(
                capability_id="environment.toolchains",
                display_name="Toolchain & Runtime Detection",
                category="environment",
                module_owner="environment",
                description="Inspect installed programming languages, package managers, editors, and SDKs.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.FILESYSTEM,
            ),
            CapabilityDeclaration(
                capability_id="git.cli",
                display_name="Git Version Control CLI",
                category="git",
                module_owner="git",
                description="Execute real Git status, diff, commit, branch, and remote operations.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.FILESYSTEM,
            ),
            CapabilityDeclaration(
                capability_id="docker.engine",
                display_name="Docker CLI & Container Engine",
                category="containers",
                module_owner="docker",
                description="Inspect and manage local Docker containers, images, volumes, and Compose stacks.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.CONTAINER_RUNTIME,
            ),
            CapabilityDeclaration(
                capability_id="database.engines",
                display_name="Database Drivers (SQLite, PostgreSQL, MySQL)",
                category="database",
                module_owner="databases",
                description="Connect to local SQLite files and configured PostgreSQL/MySQL servers.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.NETWORK_BINDING,
            ),
            CapabilityDeclaration(
                capability_id="hosting.providers",
                display_name="Hosting Provider Integrations",
                category="hosting",
                module_owner="hosting",
                description="Connect to Vercel, Netlify, and GitHub Pages over HTTPS APIs.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.NETWORK_BINDING,
            ),
            CapabilityDeclaration(
                capability_id="quality.runners",
                display_name="Test & Linter Execution",
                category="quality",
                module_owner="quality",
                description="Run project test suites and linters inside approved project workspaces.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.PROCESS_CONTROL,
            ),
            CapabilityDeclaration(
                capability_id="monitoring.psutil",
                display_name="Real-Time Resource Telemetry",
                category="monitoring",
                module_owner="monitoring",
                description="Inspect CPU, memory, disk, network, and OS development processes safely.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.PROCESS_CONTROL,
            ),
            CapabilityDeclaration(
                capability_id="ai.local_gpu",
                display_name="Local AI GPU Hardware Acceleration",
                category="ai",
                module_owner="ai",
                description="Inspect hardware acceleration capabilities with clean fallback to CPU inference.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.GPU_COMPUTE,
                fallback_strategy="cpu-inference",
            ),
            CapabilityDeclaration(
                capability_id="ai.browser_automation",
                display_name="Authorized Browser CDP Automation",
                category="ai",
                module_owner="ai",
                description="Connect headless Chromium/Edge strictly to user-allowlisted domains.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.BROWSER_AUTOMATION,
            ),
            CapabilityDeclaration(
                capability_id="desktop.folder_open",
                display_name="Native OS Folder & Editor Launch",
                category="desktop",
                module_owner="projects",
                description="Open registered workspace folders or editors on the local desktop machine.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.FILESYSTEM,
                requires_desktop_client=True,
            ),
            CapabilityDeclaration(
                capability_id="updates.installer",
                display_name="OS Update & Integrity Workflow",
                category="updates",
                module_owner="system",
                description="Evaluate HTTPS release manifests, migration safety, and OS installer procedures.",
                supported_platforms=all_desktop,
                permission_category=PermissionCategory.FILESYSTEM,
                requires_desktop_client=True,
            ),
        ]
        for decl in declarations:
            reg.register(decl)
        _DEFAULT_CAPABILITY_REGISTRY = reg
    return _DEFAULT_CAPABILITY_REGISTRY
