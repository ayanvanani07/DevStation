# DevStation — Phase 9: Docker & DevOps Management

---

## 1. Repository & System Audit Findings

1. **Existing Phase 3 Docker Detection (`agent/src/integrations/environment/docker_detector.py`):**
   - DevStation already implements `DockerDetector` and `DockerComposeDetector` for diagnostic scanning under `/api/v1/environment`.
   - On the target Windows 11 workstation at audit time, `C:\Program Files\Docker\Docker\resources\bin\docker.EXE` (`29.6.1`, API `1.55`, Context `desktop-linux`) is installed while the Docker Desktop Linux engine pipe (`npipe:////./pipe/dockerDesktopLinuxEngine`) is stopped.
2. **Approved Project Roots (`agent/src/models/project.py` & `agent/src/utils/path_security.py`):**
   - Compose project discovery reuses registered DevStation `Project` directories (`Project.id` and `Project.path`) validated via `path_security.py`, never scanning unrestricted OS filesystem roots and never executing discovered Compose files automatically.
3. **Secret Redaction & Activity Auditing:**
   - Reuses `is_sensitive_key()` from `agent/src/utils/secret_vault.py` to mask container environment variable values by default (`KEY=••••••••`) and logs Docker lifecycle actions into `Activity` without logging sensitive env values.
4. **Navigation (`frontend/src/routes/navigation.js`):**
   - Replaces the planned `/docker` entry (`phase: 9`) with `/docker`, `/docker/containers`, `/docker/containers/:containerId`, `/docker/images`, `/docker/volumes`, `/docker/networks`, `/docker/compose`, and `/docker/compose/:projectId`.

---

## 2. Docker Engine & CLI Prerequisites (Windows 11)

- **Docker Engine / Docker Desktop on Windows:** Supported via Docker CLI v20.10+ / Engine API and Docker Compose v2 (`docker compose`). Requires either Docker Desktop running (Linux/WSL2 backend named pipe `//./pipe/dockerDesktopLinuxEngine` or Windows engine pipe `//./pipe/docker_engine`) or another configured local Docker context.
- **No Auto-Start Policy:** DevStation inspects Docker CLI, Compose, active context, and Engine connectivity safely without ever starting Docker Desktop automatically or installing tools silently.

---

## 3. Architecture: Controlled Docker CLI Integration

DevStation integrates with Docker via a centralized, allowlisted **argument-array CLI runner** (`agent/src/integrations/docker/client.py`):
- **Why Controlled CLI vs SDK:** Docker Desktop on Windows uses context-switched named pipes and embeds Compose v2 (`docker compose`) inside the Docker CLI binary rather than the standalone Python SDK (`docker` PyPI package lacks Compose v2 support and adds `pywin32` named-pipe coupling on Python 3.13). Running argument-list `subprocess.run(..., shell=False)` with machine-readable `--format json` provides unified support for containers, images, volumes, networks, contexts, stats, exec, and Docker Compose v2 with zero extra third-party dependencies.
- **Clean Error Separation:** Classifies `cli_missing`, `daemon_stopped`, `permission_denied`, `not_found`, `timeout`, and Engine CLI errors cleanly with actionable troubleshooting hints.

---

## 4. Supported Operations & Safety Controls

- **Environment & Contexts:** Status/info inspection (`docker version`, `docker info`), context listing (`docker context ls`), and explicit confirmation-gated context switching (`confirm_switch: true`). Remote Docker host connections are never auto-exposed without user-configured Docker contexts.
- **Containers:** List running/stopped, inspect mounts/ports/networks/restarts and masked env vars, start/stop/restart/pause/unpause, remove (with confirmation; running containers additionally require `force: true` + `confirm_force_remove: true`), bounded tail logs (`<= 2000` lines), live `docker stats --no-stream` resource snapshot (explicit `null` when unavailable rather than fake zeros), and scoped command execution inside running containers (`docker exec`)—never a host terminal.
- **Images:** List, inspect layers/history & associated containers, pull image, confirmation-gated image removal (checking referencing containers first; never prunes automatically).
- **Volumes:** List, inspect mountpoints & associated containers, create, strong-confirmation deletion warning of permanent persistent data loss (never exposes host volume directory browsing).
- **Networks:** List, inspect driver/scope/IPAM subnets/connected containers, create (`bridge`, `host`, `none`, etc.), confirmation-gated deletion checking connected containers first.
- **Docker Compose:** Read-only discovery of `compose.yaml`, `compose.yml`, `docker-compose.yaml`, and `docker-compose.yml` inside registered DevStation project directories, `config` inspection, `ps`, `logs`, non-destructive (`start`, `stop`, `restart`, `pull`, `build`), and confirmation-gated `up` / `down` executed strictly from the validated project directory.

---

## 5. Known Platform Differences & Limitations

- Windows Docker Desktop stopped state yields Engine unreachable (`daemon_stopped`) until the developer starts Docker Desktop or enables WSL2 Docker.
- Live WebSocket log streaming is modeled via controlled on-demand polling/manual refresh (`--tail`) to avoid runaway background handles across Windows named pipes.
- `pause`/`unpause` behavior depends on the active Engine cgroup driver (supported on Docker Desktop Linux containers; not supported on Windows native process isolation).
