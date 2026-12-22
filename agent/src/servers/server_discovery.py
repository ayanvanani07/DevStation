"""Read-only local server auto-discovery across registered DevStation projects."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.project import Project
from src.models.terminal_server import LocalServer
from src.servers.schemas import DiscoveredServerCandidate


def _parse_package_json(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None


def _read_text_safe(path: Path, limit: int = 32768) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def _discover_project_root(
    project: Project,
    root: Path,
    existing_keys: set[tuple[str, str]],
) -> List[DiscoveredServerCandidate]:
    found: List[DiscoveredServerCandidate] = []
    if not root.exists() or not root.is_dir():
        return found

    # Check both root and common single-level subdirectories (frontend, backend, agent, client, server)
    search_dirs: List[tuple[Path, str]] = [(root, "")]
    for sub_name in ("frontend", "client", "web", "app", "backend", "agent", "server", "api"):
        sub = root / sub_name
        if sub.exists() and sub.is_dir():
            search_dirs.append((sub, f" ({sub_name})"))

    for directory, label_suffix in search_dirs:
        norm_dir = str(directory.resolve())

        # Node.js / Vite / Next.js / Angular / Express
        pkg_path = directory / "package.json"
        if pkg_path.is_file():
            pkg = _parse_package_json(pkg_path) or {}
            scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
            deps = {}
            for section in ("dependencies", "devDependencies"):
                if isinstance(pkg.get(section), dict):
                    deps.update(pkg[section])

            script_cmd = None
            if "dev" in scripts:
                script_cmd = "npm run dev"
            elif "start" in scripts:
                script_cmd = "npm run start"
            elif "serve" in scripts:
                script_cmd = "npm run serve"

            if script_cmd:
                framework = "Node.js"
                srv_type = "node"
                port = 3000
                if "vite" in deps:
                    framework = "Vite"
                    srv_type = "vite"
                    port = 5173
                elif "next" in deps:
                    framework = "Next.js"
                    srv_type = "nextjs"
                    port = 3000
                elif "@angular/core" in deps:
                    framework = "Angular"
                    srv_type = "angular"
                    port = 4200
                elif "express" in deps:
                    framework = "Express"
                    srv_type = "express"
                    port = 3000

                found.append(
                    DiscoveredServerCandidate(
                        suggested_name=f"{project.name}{label_suffix} ({framework})",
                        project_id=project.id,
                        project_name=project.name,
                        server_type=srv_type,
                        framework=framework,
                        working_directory=norm_dir,
                        startup_command=script_cmd,
                        expected_port=port,
                        health_check_url=f"http://127.0.0.1:{port}/",
                        detection_source=str(pkg_path.name),
                        confidence="high",
                        already_registered=(norm_dir.lower(), script_cmd.lower()) in existing_keys,
                    )
                )

        # Python: FastAPI / Uvicorn, Flask, Django
        req_text = ""
        for fname in ("requirements.txt", "pyproject.toml"):
            fpath = directory / fname
            if fpath.is_file():
                req_text += "\n" + _read_text_safe(fpath).lower()

        if (directory / "manage.py").is_file() and ("django" in req_text or "django" in _read_text_safe(directory / "manage.py").lower()):
            cmd = "python manage.py runserver 127.0.0.1:8000"
            found.append(
                DiscoveredServerCandidate(
                    suggested_name=f"{project.name}{label_suffix} (Django)",
                    project_id=project.id,
                    project_name=project.name,
                    server_type="django",
                    framework="Django",
                    working_directory=norm_dir,
                    startup_command=cmd,
                    expected_port=8000,
                    health_check_url="http://127.0.0.1:8000/",
                    detection_source="manage.py",
                    confidence="high",
                    already_registered=(norm_dir.lower(), cmd.lower()) in existing_keys,
                )
            )
        elif ("fastapi" in req_text or "uvicorn" in req_text) and ((directory / "main.py").is_file() or (directory / "app.py").is_file()):
            module = "main:app" if (directory / "main.py").is_file() else "app:app"
            cmd = f"python -m uvicorn {module} --host 127.0.0.1 --port 8000"
            found.append(
                DiscoveredServerCandidate(
                    suggested_name=f"{project.name}{label_suffix} (FastAPI)",
                    project_id=project.id,
                    project_name=project.name,
                    server_type="fastapi",
                    framework="FastAPI",
                    working_directory=norm_dir,
                    startup_command=cmd,
                    expected_port=8000,
                    health_check_url="http://127.0.0.1:8000/docs",
                    detection_source="requirements.txt / main.py",
                    confidence="high" if "fastapi" in req_text else "medium",
                    already_registered=(norm_dir.lower(), cmd.lower()) in existing_keys,
                )
            )
        elif "flask" in req_text and (directory / "app.py").is_file():
            cmd = "python -m flask run --host 127.0.0.1 --port 5000"
            found.append(
                DiscoveredServerCandidate(
                    suggested_name=f"{project.name}{label_suffix} (Flask)",
                    project_id=project.id,
                    project_name=project.name,
                    server_type="flask",
                    framework="Flask",
                    working_directory=norm_dir,
                    startup_command=cmd,
                    expected_port=5000,
                    health_check_url="http://127.0.0.1:5000/",
                    detection_source="app.py",
                    confidence="high",
                    already_registered=(norm_dir.lower(), cmd.lower()) in existing_keys,
                )
            )

        # PHP / Laravel
        if (directory / "artisan").is_file():
            cmd = "php artisan serve --host=127.0.0.1 --port=8000"
            found.append(
                DiscoveredServerCandidate(
                    suggested_name=f"{project.name}{label_suffix} (Laravel)",
                    project_id=project.id,
                    project_name=project.name,
                    server_type="laravel",
                    framework="Laravel",
                    working_directory=norm_dir,
                    startup_command=cmd,
                    expected_port=8000,
                    health_check_url="http://127.0.0.1:8000/",
                    detection_source="artisan",
                    confidence="high",
                    already_registered=(norm_dir.lower(), cmd.lower()) in existing_keys,
                )
            )
        elif (directory / "composer.json").is_file() and (directory / "public" / "index.php").is_file():
            cmd = "php -S 127.0.0.1:8080 -t public"
            found.append(
                DiscoveredServerCandidate(
                    suggested_name=f"{project.name}{label_suffix} (PHP)",
                    project_id=project.id,
                    project_name=project.name,
                    server_type="php",
                    framework="PHP Built-in Server",
                    working_directory=norm_dir,
                    startup_command=cmd,
                    expected_port=8080,
                    health_check_url="http://127.0.0.1:8080/",
                    detection_source="composer.json",
                    confidence="medium",
                    already_registered=(norm_dir.lower(), cmd.lower()) in existing_keys,
                )
            )

    return found


def discover_servers_for_projects(
    db: Session,
    project_id: Optional[int] = None,
) -> List[DiscoveredServerCandidate]:
    """Perform read-only discovery of local dev server commands without running anything."""
    existing_keys = {
        (srv.working_directory.lower(), srv.startup_command.lower())
        for srv in db.execute(select(LocalServer)).scalars().all()
    }
    stmt = select(Project)
    if project_id is not None:
        stmt = stmt.where(Project.id == project_id)
    projects = db.execute(stmt.order_by(Project.name.asc())).scalars().all()

    candidates: List[DiscoveredServerCandidate] = []
    for project in projects:
        candidates.extend(_discover_project_root(project, Path(project.path), existing_keys))
    return candidates
