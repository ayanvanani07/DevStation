"""DevStation Universal System Abstraction Layer."""

from src.system.contracts import (
    AdapterMetadata,
    ArchitectureFamily,
    CapabilityAssessment,
    CapabilityDeclaration,
    CapabilityState,
    PermissionCategory,
    PlatformAdapter,
    PlatformFamily,
    PlatformInfo,
    PrivilegeStatus,
)
from src.system.registry import (
    CapabilityRegistry,
    PlatformAdapterRegistry,
    get_capability_registry,
    get_platform_adapter_registry,
)

__all__ = [
    "AdapterMetadata",
    "ArchitectureFamily",
    "CapabilityAssessment",
    "CapabilityDeclaration",
    "CapabilityRegistry",
    "CapabilityState",
    "PermissionCategory",
    "PlatformAdapter",
    "PlatformAdapterRegistry",
    "PlatformFamily",
    "PlatformInfo",
    "PrivilegeStatus",
    "get_capability_registry",
    "get_platform_adapter_registry",
]
