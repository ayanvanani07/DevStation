# DevStation Universal System Intelligence — Master Plan

**Goal:** Transform DevStation incrementally into a cross-platform, hardware-aware, capability-indexed, and permission-intelligent developer platform while keeping the Windows 11 (`v1.0.0-rc.1` baseline) release stable and verifiable at every step.

---

## 1. Guiding Constraints

1. **Incremental Delivery:** Implement phase by phase in dependency order (`Phase 1` through `Phase 10`). Never mix speculative unfinished layers into active production paths.
2. **Preserve Working Features:** All Phases 1–21 features, SQLite user databases, Alembic migrations (`0001`–`0015`+), and security policies remain intact.
3. **Honest Reporting:** Never claim macOS or Linux behaviors are runtime-verified while developing on a Windows host. Distinguish verified host checks from cross-platform contract unit tests cleanly.
4. **Least Privilege:** Never run DevStation elevated by default; evaluate OS privileges accurately and use explicit OS-native elevation only if a specific operation requires it.
5. **Single Source of Version Truth:** Centralize version, API contract, schema revision, build target, channel, and upgrade safety checks across Desktop, Agent, Frontend, and CI/CD.

---

## 2. Sequenced Phase Roadmap

### Phase 1: Cross-Platform Foundation & Centralized Version Management (Current Foundation)
- Centralized root `version.json` manifest + sync verification script (`scripts/sync-version.js`).
- Backend `src/system/` abstraction contracts (`PlatformAdapter`, `PlatformInfo`, `CapabilityDeclaration`, `CapabilityAssessment`, `CapabilityState`, `AdapterMetadata`) and `PlatformAdapterRegistry` + `CapabilityRegistry`.
- Real `WindowsPlatformAdapter` (detecting real Windows release/build, CPU architecture, privilege/elevation state, filesystem paths, shell/container/vault capabilities) + structured `MacOSPlatformAdapter` & `LinuxPlatformAdapter` contracts (honestly reporting `UNSUPPORTED_PLATFORM` when queried from another host unless contract-tested cleanly).
- Centralized Version & Release Engineering services (`VersionService`, `BuildMetadataService`, `ReleaseChannelService`, `AgentCompatibilityService`, `DatabaseMigrationSafetyService`, `UpdateManager`, `ReleaseNotesService`).
- SQLite models & Alembic `0016_universal_system_foundation.py`.
- Authenticated `/api/v1/system/{platform,adapters,capabilities,version,compatibility,updates,release-notes}` endpoints + Desktop↔Agent compatibility handshake + Frontend `/system` views and Settings Version/Channel controls.

### Phase 2: Operating System & Distro Detection
- Deep OS inspection across Windows (10/11 build/edition/WSL availability), macOS (`sw_vers`, Rosetta 2, Xcode CLT presence), and Linux (`/etc/os-release`, kernel, desktop/display server `Wayland`/`X11`, `systemd` availability).
- Normalized `PlatformProfile` persisted cleanly.

### Phase 3: Cross-Platform Storage, Process, Shell & Browser Adapters
- Extract OS-specific logic out of legacy services into pluggable adapters:
  - POSIX PTY (`pty`/`termios`) alongside Windows `pywinpty`
  - Shell discovery (`zsh`, `bash`, `fish`, `sh` alongside `cmd`, `powershell`, `pwsh`, Git Bash, WSL)
  - Cross-platform open-folder (`explorer` / `open` / `xdg-open`), editors, browsers, and process protection sets.

### Phase 4: Hardware & Architecture Intelligence
- CPU vendor/architecture/instruction set/topology detection (`x86_64`, `arm64`).
- Physical RAM, thermal/power mode awareness (where exposed legitimately by OS).
- Multi-vendor GPU intelligence (`NVIDIA NVML/nvidia-smi`, `AMD ROCm/DXGI`, `Intel GPU`, `Apple Silicon Unified Memory / Metal`) without fabricating VRAM metrics.

### Phase 5: Vendor Ecosystem Integration Registry
- Modular `VendorAdapter` registry separating vendor-specific probes (NVIDIA, AMD, Intel, Apple, Docker Desktop, Podman, WSL) cleanly with fallback strategies.

### Phase 6: Native Permission & Authorization Architecture
- Inspect OS privilege models accurately: Windows UAC/Elevation/Developer Mode, macOS TCC/Keychain/Automation prompts, Linux `polkit`/groups/capabilities/Flatpak or sandbox hints.
- Track `PermissionRequirement` states (`GRANTED`, `DENIED`, `PROMPT_REQUIRED`, `NOT_APPLICABLE`, `UNAVAILABLE`) without faking OS prompts.

### Phase 7: Cross-Platform Security, Credential Vaults & Filesystem Safety
- Abstract `secret_vault.py` behind OS credential backends: Windows DPAPI, macOS Keychain adapter contract, Linux Secret Service (`libsecret`) / encrypted keystore fallback (explicitly flagging insecure plaintext fallbacks instead of silent base64).

### Phase 8: Capability-Aware Feature Matrix & Graceful Degradation
- Wire every DevStation module (Local AI GPU offload, Terminal PTY, Docker Engine, Hosting, Monitoring) to inspect `CapabilityRegistry` assessments and explain requirements + safe fallbacks transparently in the UI.

### Phase 9: System Diagnostics, Repair Guidance & Cross-Platform Tooling
- Bundle diagnostics export (redacted system profile, capability snapshot, Alembic migration safety status, logs) and OS-tailored repair guidance.

### Phase 10: Packaging, Release Automation, Multi-OS Updates & Validation
- Cross-platform Electron/PyInstaller packaging targets (Windows NSIS/MSIX, macOS DMG/notarization metadata, Linux AppImage/DEB), signed release manifest generation, SHA-256 verification, pre-upgrade SQLite safety hooks, and release matrix verification.
