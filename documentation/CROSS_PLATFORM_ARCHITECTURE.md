# DevStation Cross-Platform Architecture

## 1. Layered Design

```text
+-------------------------------------------------------------------+
| Layer 1: Shared DevStation Application (UI + Core Services)       |
| - React SPA (Desktop & Paired Web), FastAPI Core, SQLite/Alembic  |
| - Modules depend on CapabilityRegistry & VersionService, not OS   |
+-------------------------------------------------------------------+
| Layer 2: Universal System Abstraction Layer (`agent/src/system/`) |
| - PlatformAdapter ABC, PlatformInfo, CapabilityState Enum         |
| - CapabilityDeclaration, CapabilityAssessment, HardwareSummary    |
| - PlatformAdapterRegistry & CapabilityRegistry                    |
| - VersionService, AgentCompatibilityService, UpdateManager        |
+-------------------------------------------------------------------+
| Layer 3: Platform Adapters (`agent/src/system/adapters/`)         |
| - WindowsPlatformAdapter (Win32 / Win10+11 / UAC / DPAPI / PTY)   |
| - MacOSPlatformAdapter   (Darwin / x64+arm64 / TCC / Keychain)    |
| - LinuxPlatformAdapter   (Distro / Wayland+X11 / polkit / POSIX)  |
+-------------------------------------------------------------------+
| Layer 4: Vendor & Device Ecosystem (Phase 4-5)                    |
| - Pluggable Vendor Probes (NVIDIA, AMD, Intel, Apple, Docker/WSL) |
+-------------------------------------------------------------------+
| Layer 5: Native Permission & Credential Security (Phase 6-7)      |
| - Read-only OS authorization introspection & user-approved gates  |
+-------------------------------------------------------------------+
| Layer 6: Diagnostics, Versioning & Release Safety (Cross-Cutting) |
| - Unified `version.json`, Desktop <-> Agent Handshake             |
| - Migration Safety Check + Signed Update Manifest Evaluation      |
+-------------------------------------------------------------------+
```

---

## 2. Capability Truth Model

DevStation never conflates missing permissions, missing runtimes, and unsupported OS hosts:

| `CapabilityState` | Meaning |
|---|---|
| `supported` | Verified usable on the active OS, architecture, and privilege context. |
| `degraded` | Core feature works with a reduced or fallback implementation (e.g., CPU-only local AI or piped terminal fallback). |
| `requires_permission` | Hardware/tool exists, but OS-level permission or group membership is needed (e.g., Docker socket access, TCC prompt). |
| `requires_dependency` | Supported on this OS, but an external CLI/runtime/driver is not installed (e.g., Git CLI, Docker Engine, `nvidia-smi`). |
| `unsupported_hardware` | OS supports the class of feature, but required hardware is absent on this device. |
| `unsupported_platform` | Feature relies on an OS mechanism unavailable on the host OS. |
| `disabled_by_policy` | Blocked explicitly by DevStation security scope, read-only web pairing restriction, or configuration. |
| `unknown` | Detection has not run or host inspection returned indeterminate state. |

---

## 3. Centralized Version & Handshake Architecture

```text
version.json (Single Source of Truth)
   |-- package.json & frontend/package.json
   |-- agent/config.py (fallback aligned cleanly via sync-version check)
   |-- agent/src/versioning/ (VersionService + BuildMetadataService)
   |
   +--> /api/v1/version & /api/v1/system/version
   +--> /api/v1/system/compatibility  <-- Evaluated by Desktop & Web on startup
           |-- app_version / min_compatible_desktop_version
           |-- api_version & api_prefix
           |-- schema_version & alembic head match verification
           |-- platform adapter & channel status
```

1. **Desktop ↔ Agent Compatibility Handshake:** On startup, the renderer fetches `/api/v1/system/compatibility` alongside Electron `getAppInfo()` (Desktop client version + OS/arch) and validates semantic version/schema compatibility before hiding or warning about mismatch.
2. **Release Channels:** Users can inspect and configure preferred release channels (`stable`, `rc`, `beta`, `nightly`, `manual`) stored safely in SQLite (`ReleaseChannelPreference`) and exposed via `/api/v1/system/updates`.
3. **Update Integrity & Migration Safety:**
   - Only `https://` update manifests are accepted (`Settings.validate_startup_config()`).
   - Manifest verification evaluates SHA-256 checksum presence, signature/publisher verification status (`verified`, `checksum_only`, `unsigned`), target OS/arch asset match, and whether existing SQLite migrations + pre-migration backup safety are healthy before permitting upgrade recommendations.
   - DevStation never downloads or runs unsigned binaries silently.
