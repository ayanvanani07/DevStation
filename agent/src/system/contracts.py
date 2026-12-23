"""DevStation Universal System Abstraction Layer contracts and data structures."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PlatformFamily(str, Enum):
    """Normalized operating system families supported or targeted by DevStation."""

    WINDOWS = "windows"
    MACOS = "macos"
    LINUX = "linux"
    UNKNOWN = "unknown"


class ArchitectureFamily(str, Enum):
    """Normalized CPU architectures."""

    X86_64 = "x64"
    ARM64 = "arm64"
    X86 = "x86"
    UNKNOWN = "unknown"


class CapabilityState(str, Enum):
    """Truthful capability state classification on the active machine."""

    SUPPORTED = "supported"
    DEGRADED = "degraded"
    REQUIRES_PERMISSION = "requires_permission"
    REQUIRES_DEPENDENCY = "requires_dependency"
    UNSUPPORTED_HARDWARE = "unsupported_hardware"
    UNSUPPORTED_PLATFORM = "unsupported_platform"
    DISABLED_BY_POLICY = "disabled_by_policy"
    UNKNOWN = "unknown"


class PermissionCategory(str, Enum):
    """Cross-platform privilege/permission classification."""

    FILESYSTEM = "filesystem"
    PROCESS_CONTROL = "process_control"
    ELEVATION = "elevation"
    CREDENTIAL_VAULT = "credential_vault"
    CONTAINER_RUNTIME = "container_runtime"
    NETWORK_BINDING = "network_binding"
    BROWSER_AUTOMATION = "browser_automation"
    GPU_COMPUTE = "gpu_compute"
    NONE = "none"


class PrivilegeStatus(BaseModel):
    """Normalized read-only privilege status of the running DevStation agent process."""

    is_elevated: bool = False
    privilege_level: str = "standard_user"  # standard_user | elevated_admin | root | unknown
    elevation_mechanism: str = "unknown"  # uac | sudo_or_tcc | polkit_or_sudo | unknown
    can_request_elevation: bool = False
    details: str = ""
    warnings: List[str] = Field(default_factory=list)


class PlatformInfo(BaseModel):
    """Normalized operating system and hardware host descriptor."""

    platform_family: PlatformFamily
    os_name: str
    os_version: str
    os_release: str
    os_build: Optional[str] = None
    distro_id: Optional[str] = None
    distro_name: Optional[str] = None
    architecture: ArchitectureFamily
    raw_machine: str
    hostname: str
    cpu_logical_cores: int
    cpu_physical_cores: Optional[int] = None
    python_version: str
    is_wsl: bool = False
    wsl_available: bool = False
    display_server: Optional[str] = None
    runtime_verified_host: bool = False
    details: Dict[str, Any] = Field(default_factory=dict)


class AdapterMetadata(BaseModel):
    """Metadata describing a registered platform adapter implementation."""

    adapter_id: str
    platform_family: PlatformFamily
    display_name: str
    adapter_version: str = "1.0.0"
    active_on_host: bool = False
    runtime_verified_on_host: bool = False
    verification_status: str = "unverified"  # verified_host | contract_only | inactive
    notes: str = ""


class CapabilityDeclaration(BaseModel):
    """Static metadata declaring a DevStation capability evaluated against platform adapters."""

    capability_id: str
    display_name: str
    category: str
    module_owner: str
    description: str
    supported_platforms: List[PlatformFamily]
    permission_category: PermissionCategory = PermissionCategory.NONE
    requires_desktop_client: bool = False
    fallback_strategy: Optional[str] = None


class CapabilityAssessment(BaseModel):
    """Runtime evaluation result of a capability for the current host & client context."""

    capability_id: str
    display_name: str
    category: str
    module_owner: str
    state: CapabilityState
    supported_platforms: List[PlatformFamily]
    permission_category: PermissionCategory
    available: bool
    degraded: bool = False
    reason: str
    implementation_backend: Optional[str] = None
    fallback_strategy: Optional[str] = None
    remediation: Optional[str] = None
    requires_desktop_client: bool = False
    checked_at: str


def normalize_architecture(machine: str) -> ArchitectureFamily:
    """Map platform.machine() variants cleanly onto standard ArchitectureFamily."""
    val = (machine or "").strip().lower()
    if val in {"amd64", "x86_64", "x64"}:
        return ArchitectureFamily.X86_64
    if val in {"arm64", "aarch64", "armv8l"}:
        return ArchitectureFamily.ARM64
    if val in {"i386", "i686", "x86"}:
        return ArchitectureFamily.X86
    return ArchitectureFamily.UNKNOWN


class PlatformAdapter(ABC):
    """Contract implemented cleanly by each OS platform adapter (Windows, macOS, Linux)."""

    platform_family: PlatformFamily
    adapter_id: str
    display_name: str
    adapter_version: str = "1.0.0"

    @abstractmethod
    def matches_host(self, system_name: Optional[str] = None) -> bool:
        """Return True if this adapter matches the active or supplied OS system string."""

    @abstractmethod
    def metadata(self, active: bool) -> AdapterMetadata:
        """Describe adapter readiness and verification status honestly."""

    @abstractmethod
    def inspect_platform(self) -> PlatformInfo:
        """Collect normalized host OS, architecture, and runtime metadata safely."""

    @abstractmethod
    def inspect_privileges(self) -> PrivilegeStatus:
        """Inspect current process privilege status without modifying OS state or elevating."""

    @abstractmethod
    def assess_capability(
        self,
        declaration: CapabilityDeclaration,
        *,
        is_desktop_client: bool = True,
    ) -> CapabilityAssessment:
        """Evaluate a declared capability truthfully against the active platform."""

    @abstractmethod
    def list_upgrade_steps(self, target_version: str) -> List[str]:
        """Return verified manual/assisted upgrade steps appropriate for this OS."""
