"""Platform adapter exports."""

from src.system.adapters.linux_adapter import LinuxPlatformAdapter
from src.system.adapters.macos_adapter import MacOSPlatformAdapter
from src.system.adapters.windows_adapter import WindowsPlatformAdapter

__all__ = [
    "LinuxPlatformAdapter",
    "MacOSPlatformAdapter",
    "WindowsPlatformAdapter",
]
