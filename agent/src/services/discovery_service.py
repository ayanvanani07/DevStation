"""Read-only project discovery and technology inspection service."""

import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

_IGNORED_SCAN_DIRS: Set[str] = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    "target",
    ".next",
    ".nuxt",
    "vendor",
}

_NODE_FRAMEWORKS: Dict[str, str] = {
    "react": "React",
    "next": "Next.js",
    "vite": "Vite",
    "electron": "Electron",
    "vue": "Vue.js",
    "nuxt": "Nuxt",
    "@angular/core": "Angular",
    "svelte": "Svelte",
    "express": "Express",
    "fastify": "Fastify",
    "@nestjs/core": "NestJS",
    "tailwindcss": "Tailwind CSS",
}

_PYTHON_FRAMEWORKS: Dict[str, str] = {
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic",
    "uvicorn": "Uvicorn",
    "streamlit": "Streamlit",
    "pytest": "Pytest",
}


@dataclass
class DetectedTechItem:
    """Single detected technology or framework item."""

    name: str
    category: str
    detection_source: str
    version: Optional[str] = None


@dataclass
class DiscoveryResult:
    """Read-only inspection summary for a candidate or registered project directory."""

    suggested_name: str
    path: str
    primary_technology: str
    detected_technologies: List[str] = field(default_factory=list)
    detected_frameworks: List[str] = field(default_factory=list)
    package_manager: Optional[str] = None
    manifest_files: List[str] = field(default_factory=list)
    has_git: bool = False
    git_branch: Optional[str] = None
    git_remote_url: Optional[str] = None
    last_modified_at: Optional[str] = None
    technology_items: List[DetectedTechItem] = field(default_factory=list)


def _add_item(
    items: List[DetectedTechItem],
    seen: Set[Tuple[str, str, str]],
    name: str,
    category: str,
    source: str,
    version: Optional[str] = None,
) -> None:
    key = (name, category, source)
    if key not in seen:
        seen.add(key)
        items.append(
            DetectedTechItem(
                name=name,
                category=category,
                detection_source=source,
                version=version,
            )
        )


def _inspect_package_json(
    pkg_file: Path,
    rel_source: str,
    items: List[DetectedTechItem],
    seen: Set[Tuple[str, str, str]],
    languages: List[str],
    frameworks: List[str],
    pkg_managers: List[str],
) -> Optional[str]:
    try:
        data = json.loads(pkg_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if "Node.js" not in languages:
        languages.append("Node.js")
    _add_item(items, seen, "Node.js", "runtime", rel_source)

    deps: Dict[str, str] = {}
    for section in ("dependencies", "devDependencies"):
        sec_val = data.get(section)
        if isinstance(sec_val, dict):
            deps.update({k: str(v) for k, v in sec_val.items()})

    if "typescript" in deps:
        if "TypeScript" not in languages:
            languages.append("TypeScript")
        _add_item(items, seen, "TypeScript", "language", rel_source, deps.get("typescript"))

    for dep_name, label in _NODE_FRAMEWORKS.items():
        if dep_name in deps:
            if label not in frameworks:
                frameworks.append(label)
            _add_item(items, seen, label, "framework", rel_source, deps.get(dep_name))

    parent = pkg_file.parent
    detected_pm = None
    if (parent / "pnpm-lock.yaml").exists():
        detected_pm = "pnpm"
    elif (parent / "yarn.lock").exists():
        detected_pm = "yarn"
    elif (parent / "bun.lockb").exists() or (parent / "bun.lock").exists():
        detected_pm = "bun"
    elif (parent / "package-lock.json").exists():
        detected_pm = "npm"
    elif isinstance(data.get("packageManager"), str):
        detected_pm = data["packageManager"].split("@", 1)[0]
    else:
        detected_pm = "npm"

    if detected_pm not in pkg_managers:
        pkg_managers.append(detected_pm)
    _add_item(items, seen, detected_pm, "package_manager", rel_source)

    pkg_name = data.get("name")
    return pkg_name.strip() if isinstance(pkg_name, str) and pkg_name.strip() else None


def _inspect_python_manifests(
    scan_dir: Path,
    rel_prefix: str,
    items: List[DetectedTechItem],
    seen: Set[Tuple[str, str, str]],
    languages: List[str],
    frameworks: List[str],
    pkg_managers: List[str],
    manifests: List[str],
) -> None:
    req_file = scan_dir / "requirements.txt"
    pyproject_file = scan_dir / "pyproject.toml"
    pipfile = scan_dir / "Pipfile"

    raw_text = ""
    sources: List[str] = []

    if req_file.is_file():
        rel = f"{rel_prefix}requirements.txt"
        manifests.append(rel)
        sources.append(rel)
        try:
            raw_text += "\n" + req_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass

    if pyproject_file.is_file():
        rel = f"{rel_prefix}pyproject.toml"
        manifests.append(rel)
        sources.append(rel)
        try:
            raw_text += "\n" + pyproject_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass

    if not sources:
        return

    if "Python" not in languages:
        languages.append("Python")
    _add_item(items, seen, "Python", "language", sources[0])

    lower_text = raw_text.lower()
    for pkg_name, label in _PYTHON_FRAMEWORKS.items():
        if re.search(rf"(?<![a-z0-9_-]){re.escape(pkg_name)}(?![a-z0-9_-])", lower_text):
            if label not in frameworks:
                frameworks.append(label)
            _add_item(items, seen, label, "framework", sources[0])

    if (scan_dir / "uv.lock").exists():
        pm = "uv"
    elif (scan_dir / "poetry.lock").exists():
        pm = "poetry"
    elif pipfile.exists():
        pm = "pipenv"
    else:
        pm = "pip"

    if pm not in pkg_managers:
        pkg_managers.append(pm)
    _add_item(items, seen, pm, "package_manager", sources[0])


def _read_git_basic_info(root: Path) -> Tuple[Optional[str], Optional[str]]:
    """Read current branch and origin URL via Git CLI without modifying repository state."""
    branch: Optional[str] = None
    remote_url: Optional[str] = None
    try:
        branch_res = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=4,
            shell=False,
        )
        if branch_res.returncode == 0:
            val = branch_res.stdout.strip()
            if val:
                branch = val

        remote_res = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=4,
            shell=False,
        )
        if remote_res.returncode == 0:
            val = remote_res.stdout.strip()
            if val:
                remote_url = val
    except (OSError, subprocess.SubprocessError):
        pass
    return branch, remote_url


def _scan_directory_manifests(
    scan_dir: Path,
    rel_prefix: str,
    items: List[DetectedTechItem],
    seen: Set[Tuple[str, str, str]],
    languages: List[str],
    frameworks: List[str],
    pkg_managers: List[str],
    manifests: List[str],
) -> Optional[str]:
    suggested_from_manifest: Optional[str] = None

    pkg_json = scan_dir / "package.json"
    if pkg_json.is_file():
        rel = f"{rel_prefix}package.json"
        manifests.append(rel)
        found_name = _inspect_package_json(
            pkg_json, rel, items, seen, languages, frameworks, pkg_managers
        )
        if not rel_prefix and found_name:
            suggested_from_manifest = found_name

    _inspect_python_manifests(
        scan_dir, rel_prefix, items, seen, languages, frameworks, pkg_managers, manifests
    )

    cargo = scan_dir / "Cargo.toml"
    if cargo.is_file():
        rel = f"{rel_prefix}Cargo.toml"
        manifests.append(rel)
        if "Rust" not in languages:
            languages.append("Rust")
        _add_item(items, seen, "Rust", "language", rel)
        if "cargo" not in pkg_managers:
            pkg_managers.append("cargo")
        _add_item(items, seen, "cargo", "package_manager", rel)

    gomod = scan_dir / "go.mod"
    if gomod.is_file():
        rel = f"{rel_prefix}go.mod"
        manifests.append(rel)
        if "Go" not in languages:
            languages.append("Go")
        _add_item(items, seen, "Go", "language", rel)
        if "go" not in pkg_managers:
            pkg_managers.append("go")
        _add_item(items, seen, "go", "package_manager", rel)

    pom = scan_dir / "pom.xml"
    if pom.is_file():
        rel = f"{rel_prefix}pom.xml"
        manifests.append(rel)
        if "Java" not in languages:
            languages.append("Java")
        _add_item(items, seen, "Java", "language", rel)
        if "maven" not in pkg_managers:
            pkg_managers.append("maven")
        _add_item(items, seen, "maven", "package_manager", rel)

    for gradle_name in ("build.gradle", "build.gradle.kts"):
        gradle = scan_dir / gradle_name
        if gradle.is_file():
            rel = f"{rel_prefix}{gradle_name}"
            manifests.append(rel)
            lang = "Kotlin" if gradle_name.endswith(".kts") else "Java"
            if lang not in languages:
                languages.append(lang)
            _add_item(items, seen, lang, "language", rel)
            if "gradle" not in pkg_managers:
                pkg_managers.append("gradle")
            _add_item(items, seen, "gradle", "package_manager", rel)

    composer = scan_dir / "composer.json"
    if composer.is_file():
        rel = f"{rel_prefix}composer.json"
        manifests.append(rel)
        if "PHP" not in languages:
            languages.append("PHP")
        _add_item(items, seen, "PHP", "language", rel)
        if "composer" not in pkg_managers:
            pkg_managers.append("composer")
        _add_item(items, seen, "composer", "package_manager", rel)

    gemfile = scan_dir / "Gemfile"
    if gemfile.is_file():
        rel = f"{rel_prefix}Gemfile"
        manifests.append(rel)
        if "Ruby" not in languages:
            languages.append("Ruby")
        _add_item(items, seen, "Ruby", "language", rel)
        if "bundler" not in pkg_managers:
            pkg_managers.append("bundler")
        _add_item(items, seen, "bundler", "package_manager", rel)

    for docker_name in ("Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yaml"):
        if (scan_dir / docker_name).is_file():
            rel = f"{rel_prefix}{docker_name}"
            manifests.append(rel)
            if "Docker" not in languages:
                languages.append("Docker")
            _add_item(items, seen, "Docker", "container", rel)

    return suggested_from_manifest


def inspect_project_directory(project_root: Path) -> DiscoveryResult:
    """Inspect a validated project directory read-only to detect languages and tools."""
    items: List[DetectedTechItem] = []
    seen: Set[Tuple[str, str, str]] = set()
    languages: List[str] = []
    frameworks: List[str] = []
    pkg_managers: List[str] = []
    manifests: List[str] = []

    suggested_name = _scan_directory_manifests(
        project_root, "", items, seen, languages, frameworks, pkg_managers, manifests
    )

    # Also inspect immediate non-ignored child directories (supports monorepos/multi-tier apps).
    try:
        for child in sorted(project_root.iterdir(), key=lambda p: p.name.lower()):
            if child.is_dir() and child.name not in _IGNORED_SCAN_DIRS and not child.name.startswith("."):
                _scan_directory_manifests(
                    child,
                    f"{child.name}/",
                    items,
                    seen,
                    languages,
                    frameworks,
                    pkg_managers,
                    manifests,
                )
    except OSError:
        pass

    has_git = (project_root / ".git").exists()
    git_branch: Optional[str] = None
    git_remote_url: Optional[str] = None
    if has_git:
        _add_item(items, seen, "Git", "vcs", ".git")
        git_branch, git_remote_url = _read_git_basic_info(project_root)

    try:
        mtime = project_root.stat().st_mtime
        last_modified = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
    except OSError:
        last_modified = None

    primary_tech = languages[0] if languages else "unknown"
    package_manager = ", ".join(pkg_managers) if pkg_managers else None

    return DiscoveryResult(
        suggested_name=suggested_name or project_root.name,
        path=str(project_root),
        primary_technology=primary_tech,
        detected_technologies=languages,
        detected_frameworks=frameworks,
        package_manager=package_manager,
        manifest_files=manifests,
        has_git=has_git,
        git_branch=git_branch,
        git_remote_url=git_remote_url,
        last_modified_at=last_modified,
        technology_items=items,
    )
