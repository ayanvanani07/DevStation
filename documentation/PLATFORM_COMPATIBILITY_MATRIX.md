# DevStation Platform Compatibility Matrix

**Last Updated:** 2026-12-23  
**Important Rule:** Status entries distinguish **Runtime Verified** (actually executed on that OS/hardware) from **Contract Implemented / Unit Tested** (adapter contract present and unit-tested with explicit platform mocks) and **Planned** (scheduled in upcoming Universal System Intelligence phases).

---

## 1. Platform Support Summary

| Platform | Target Architectures | Overall Status | Verification Note |
|---|---|---|---|
| **Windows 11 / Windows 10** | `x86_64` (`AMD64`), `arm64` (planned binary build) | **Active Production Baseline (`1.0.0-rc.1`)** | Primary host runtime verified on Windows 11 `x64`. |
| **macOS** | Apple Silicon (`arm64`), Intel (`x86_64`) | **Phase 1 Adapter Contract Implemented (Unverified Runtime)** | Adapter interface & capability declarations present; requires real macOS host CI runner before labeling runtime-verified. |
| **Linux** (Ubuntu, Fedora, Arch, etc.) | `x86_64`, `arm64` | **Phase 1 Adapter Contract Implemented (Unverified Runtime)** | Adapter interface & capability declarations present; requires real Linux host CI runner before labeling runtime-verified. |

---

## 2. Subsystems & Capabilities by Operating System

| Subsystem / Capability | Windows | macOS | Linux | Fallback / Security Note |
|---|---|---|---|---|
| **Core FastAPI Agent + SQLite WAL + Alembic** | Verified | Contract Ready | Contract Ready | Pure Python + SQLAlchemy; requires OS host verification for file permissions. |
| **Project Discovery & Git Operations** | Verified | Planned Host Verification | Planned Host Verification | Uses cross-platform `git` CLI & `path_security.py`. |
| **API Workbench & Database Manager** | Verified | Contract Ready | Contract Ready | Pure Python HTTPX & SQLAlchemy drivers. |
| **Interactive PTY Terminal** | Verified (`pywinpty` ConPTY + piped fallback) | Planned Phase 3 (`pty`/`termios`) | Planned Phase 3 (`pty`/`termios`) | Windows uses ConPTY; POSIX PTY adapter scheduled for Phase 3. |
| **Credential Vault Encryption** | Verified (Windows DPAPI `CryptProtectData`) | Planned Phase 7 (Keychain `SecKeychain`) | Planned Phase 7 (Secret Service / Encrypted Vault) | Non-Windows `b64` fallback in `secret_vault.py` flagged as degraded until Phase 7 native vaults. |
| **Privilege / Elevation Introspection** | Verified (`IsUserAnAdmin` read-only) | Contract (`os.geteuid` / TCC probe planned) | Contract (`os.geteuid` / `polkit` probe planned) | Never launches elevated by default. |
| **OS Folder & Editor Launch** | Verified (`explorer.exe`, Windows IDE paths) | Planned Phase 3 (`open`, `.app` bundles) | Planned Phase 3 (`xdg-open`, `.desktop` / PATH) | Desktop-only scopes enforced in both desktop & paired web modes. |
| **Hardware & GPU Detection** | Verified (`psutil` + `nvidia-smi`) | Planned Phase 4 (Apple Silicon / Metal telemetry) | Planned Phase 4 (`nvidia-smi` + `rocm-smi` / `sysfs`) | Missing GPU tools honestly report CPU-only mode. |
| **Desktop Packaging & Updates** | Verified (NSIS `x64` setup + `build-agent.py`) | Planned Phase 10 (`.dmg` / notarization) | Planned Phase 10 (`.AppImage` / `.deb`) | Centralized manifest schema supports OS/arch asset matching. |
