# DevStation V1.0 Installation & Upgrade Guide

See [`WINDOWS_INSTALLATION.md`](./WINDOWS_INSTALLATION.md) and [`PRODUCTION_DEPLOYMENT.md`](./PRODUCTION_DEPLOYMENT.md) for full details.

## Quick Windows 11 Installation (`1.0.0-rc.1`)
1. Run `dist\DevStation Setup 1.0.0-rc.1.exe` (or verify its `SHA-256` against `dist\DevStation-1.0.0-rc.1-CHECKSUMS.sha256`).
2. Select installation directory and Desktop / Start Menu shortcuts in the NSIS installer wizard.
3. Launch **DevStation**. No separate Python installation is required (`devstation-agent.exe` is bundled cleanly under `resources\agent-bin`).
4. Runtime user data, DPAPI keys, SQLite database, backups, and logs live safely under `%USERPROFILE%\.devstation\`.
