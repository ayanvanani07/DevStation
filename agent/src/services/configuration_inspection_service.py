"""Read-only project configuration and environment template inspector (never exposes .env secrets)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any, Dict, List

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.schema.documentation_schema import (
    ConfigFieldExplanationSchema,
    ProjectConfigFileSchema,
)
from src.services.documentation_discovery_service import (
    discover_project_documentation,
    resolve_doc_project_root,
)
from src.utils.path_security import PathValidationError, is_sensitive_filename, resolve_safe_subpath

_ENV_LINE_RE = re.compile(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$")


def _explain_package_json(text: str) -> List[ConfigFieldExplanationSchema]:
    explanations: List[ConfigFieldExplanationSchema] = []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return explanations
    if not isinstance(data, dict):
        return explanations
    mapping = {
        "name": "Package identifier used by npm/yarn/pnpm.",
        "version": "Semantic version string.",
        "scripts": "Defined npm script commands.",
        "dependencies": "Production runtime dependencies.",
        "devDependencies": "Development, test, and build dependencies.",
        "type": "Node module format (commonjs or module).",
    }
    for k, desc in mapping.items():
        if k in data:
            val = data[k]
            preview = (
                ", ".join(list(val.keys())[:8])
                if isinstance(val, dict)
                else str(val)[:120]
            )
            explanations.append(
                ConfigFieldExplanationSchema(
                    field=k,
                    explanation=desc,
                    value_preview=preview,
                    has_example_value=bool(val),
                )
            )
    return explanations


def _explain_pyproject(text: str) -> List[ConfigFieldExplanationSchema]:
    explanations: List[ConfigFieldExplanationSchema] = []
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return explanations
    proj = data.get("project") if isinstance(data.get("project"), dict) else {}
    for k, desc in (
        ("name", "Python distribution name."),
        ("version", "Package version."),
        ("requires-python", "Minimum supported Python runtime."),
        ("dependencies", "Declared runtime dependencies."),
    ):
        if k in proj:
            explanations.append(
                ConfigFieldExplanationSchema(
                    field=f"project.{k}",
                    explanation=desc,
                    value_preview=str(proj[k])[:140],
                    has_example_value=True,
                )
            )
    return explanations


def _parse_env_example(text: str) -> tuple[List[ConfigFieldExplanationSchema], List[Dict[str, Any]]]:
    explanations: List[ConfigFieldExplanationSchema] = []
    env_vars: List[Dict[str, Any]] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = _ENV_LINE_RE.match(stripped)
        if m:
            key = m.group(1)
            val = m.group(2).strip()
            has_example = bool(val) and not val.startswith(("<", "CHANGE_ME", "your_"))
            env_vars.append({"name": key, "has_example_value": has_example, "example_value": val[:120]})
            explanations.append(
                ConfigFieldExplanationSchema(
                    field=key,
                    explanation="Documented environment variable template entry.",
                    value_preview=val[:120] if val else "(empty placeholder)",
                    has_example_value=has_example,
                )
            )
    return explanations, env_vars


def inspect_project_configurations(db: Session, project_id: int) -> List[ProjectConfigFileSchema]:
    """List recognized non-secret configuration files and explain their fields safely."""
    _, root = resolve_doc_project_root(db, project_id)
    discovery = discover_project_documentation(db, project_id)
    out: List[ProjectConfigFileSchema] = []

    for entry in discovery.files:
        if entry.category != "config":
            continue
        try:
            target = resolve_safe_subpath(root, entry.file_path)
        except PathValidationError:
            continue
        if is_sensitive_filename(target.name) or not target.is_file():
            continue
        if target.stat().st_size > 256 * 1024:
            continue
        text = target.read_text(encoding="utf-8", errors="replace")
        low = target.name.lower()

        explanations: List[ConfigFieldExplanationSchema] = []
        env_vars: List[Dict[str, Any]] = []
        cfg_type = "config"

        if low.startswith(".env."):
            cfg_type = "env_template"
            explanations, env_vars = _parse_env_example(text)
        elif low == "package.json":
            cfg_type = "node_manifest"
            explanations = _explain_package_json(text)
        elif low == "pyproject.toml":
            cfg_type = "python_manifest"
            explanations = _explain_pyproject(text)
        elif low in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"):
            cfg_type = "docker_compose"
        elif low == "tsconfig.json":
            cfg_type = "typescript_config"
        elif low.startswith("requirements"):
            cfg_type = "python_requirements"

        out.append(
            ProjectConfigFileSchema(
                file_path=entry.file_path,
                config_type=cfg_type,
                content=text,
                explanations=explanations,
                env_variables=env_vars,
            )
        )
    return out
