"""Offline deterministic documentation generator using editable templates and real project metadata."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.integrations.documentation.markdown_renderer import render_markdown_to_safe_html
from src.models.documentation import DocumentationTemplate
from src.schema.documentation_schema import (
    DocumentationFileWriteRequest,
    DocumentationGenerateRequest,
    DocumentationGenerateResponse,
    DocumentationTemplateSchema,
)
from src.services.documentation_discovery_service import resolve_doc_project_root
from src.services.documentation_file_service import write_documentation_file

_BUILTIN_TEMPLATES: List[Dict[str, str]] = [
    {
        "name": "README Template",
        "template_type": "readme",
        "description": "Structured project README grounded strictly in project metadata and user inputs.",
        "template_content": "# {{project_name}}\n\n{{description}}\n\n## Tech Stack\n{{technologies}}\n\n## Installation\n```bash\n{{install_command}}\n```\n\n## Development\n```bash\n{{dev_command}}\n```\n\n## Configuration\n{{configuration}}\n\n## Usage\n{{usage}}\n\n## API Reference\n{{api_info}}\n\n## License\n{{license}}\n",
    },
    {
        "name": "CONTRIBUTING Guide",
        "template_type": "contributing",
        "description": "Contributor workflow, branching conventions, and test verification guidelines.",
        "template_content": "# Contributing to {{project_name}}\n\n## Development Setup\n```bash\n{{install_command}}\n```\n\n## Running Checks\n```bash\n{{dev_command}}\n```\n\n## Pull Request Checklist\n- Describe your changes clearly.\n- Verify tests pass before submitting.\n",
    },
    {
        "name": "CHANGELOG Template",
        "template_type": "changelog",
        "description": "Keep-a-Changelog formatted release log.",
        "template_content": "# Changelog — {{project_name}}\n\n## [Unreleased]\n### Added\n- {{usage}}\n\n### Changed\n- <!-- TODO: document changes -->\n\n### Fixed\n- <!-- TODO: document fixes -->\n",
    },
    {
        "name": "API Documentation",
        "template_type": "api_docs",
        "description": "REST endpoint reference template.",
        "template_content": "# {{project_name}} — API Documentation\n\n## Base URL\n{{api_info}}\n\n## Endpoints\n<!-- TODO: document verified API routes -->\n",
    },
    {
        "name": "Installation Guide",
        "template_type": "installation",
        "description": "Step-by-step installation guide.",
        "template_content": "# Installing {{project_name}}\n\n## Stack Requirements\n{{technologies}}\n\n## Install Steps\n```bash\n{{install_command}}\n```\n",
    },
    {
        "name": "Environment Configuration Guide",
        "template_type": "env_config",
        "description": "Environment variables and local configuration guide (never include real secret values).",
        "template_content": "# {{project_name}} — Environment Configuration\n\n{{configuration}}\n",
    },
    {
        "name": "Development Setup Guide",
        "template_type": "dev_setup",
        "description": "Local developer environment and run commands.",
        "template_content": "# {{project_name}} — Development Setup\n\n{{technologies}}\n\n## Local Commands\n```bash\n{{dev_command}}\n```\n",
    },
    {
        "name": "Architecture Overview",
        "template_type": "architecture",
        "description": "High-level component and module overview.",
        "template_content": "# {{project_name}} — Architecture Overview\n\n{{description}}\n\n## Components & Stack\n{{technologies}}\n",
    },
    {
        "name": "Deployment Guide",
        "template_type": "deployment",
        "description": "Build and production deployment checklist.",
        "template_content": "# {{project_name}} — Deployment Guide\n\n## Build & Verification\n```bash\n{{dev_command}}\n```\n\n## Environment Requirements\n{{configuration}}\n",
    },
]


def ensure_default_templates(db: Session) -> List[DocumentationTemplate]:
    """Seed starter templates idempotently if missing."""
    existing_types = {
        row[0] for row in db.query(DocumentationTemplate.template_type).all()
    }
    added = False
    for tpl in _BUILTIN_TEMPLATES:
        if tpl["template_type"] not in existing_types:
            db.add(DocumentationTemplate(**tpl))
            added = True
    if added:
        db.commit()
    return db.query(DocumentationTemplate).order_by(DocumentationTemplate.id.asc()).all()


def list_templates(db: Session) -> List[DocumentationTemplateSchema]:
    rows = ensure_default_templates(db)
    return [DocumentationTemplateSchema.model_validate(r) for r in rows]


def _render_draft(db: Session, payload: DocumentationGenerateRequest) -> Tuple[str, List[str]]:
    project, root = resolve_doc_project_root(db, payload.project_id)
    templates = ensure_default_templates(db)
    tpl = next((t for t in templates if t.template_type == payload.template_type), None)
    if tpl is None:
        raise HTTPException(
            status_code=404,
            detail=f"Documentation template '{payload.template_type}' not found.",
        )

    fields = dict(payload.fields or {})
    tech_list = list(project.detected_technologies or []) + list(project.detected_frameworks or [])
    unique_tech = ", ".join(dict.fromkeys(str(x) for x in tech_list if x))

    missing: List[str] = []

    def _val(key: str, default_val: str = "", label: Optional[str] = None) -> str:
        raw = str(fields.get(key) or "").strip()
        if raw:
            return raw
        if default_val:
            return default_val
        missing.append(label or key)
        return f"<!-- TODO: specify {label or key} -->"

    custom_body = fields.get("custom_content")
    if isinstance(custom_body, str) and custom_body.strip():
        return custom_body, []

    rendered = tpl.template_content
    replacements = {
        "{{project_name}}": _val("project_name", project.name, "project_name"),
        "{{description}}": _val("description", project.description or "", "description"),
        "{{technologies}}": _val("technologies", unique_tech, "technologies"),
        "{{install_command}}": _val("install_command", "", "install_command"),
        "{{dev_command}}": _val("dev_command", "", "dev_command"),
        "{{configuration}}": _val("configuration", "", "configuration"),
        "{{usage}}": _val("usage", "", "usage"),
        "{{api_info}}": _val("api_info", "", "api_info"),
        "{{license}}": _val("license", "", "license"),
    }
    for token, value in replacements.items():
        if token in rendered:
            rendered = rendered.replace(token, value)

    # Prune duplicated missing entries cleanly
    return rendered, sorted(set(missing))


def preview_generated_documentation(
    db: Session,
    payload: DocumentationGenerateRequest,
) -> DocumentationGenerateResponse:
    _, root = resolve_doc_project_root(db, payload.project_id)
    markdown, missing = _render_draft(db, payload)
    safe = render_markdown_to_safe_html(markdown, project_root=root, allow_external_images=False)
    return DocumentationGenerateResponse(
        project_id=payload.project_id,
        template_type=payload.template_type,
        destination_path=payload.destination_path,
        generated_markdown=markdown,
        sanitized_html=safe["sanitized_html"],
        missing_fields=missing,
        saved=False,
    )


def generate_and_save_documentation(
    db: Session,
    payload: DocumentationGenerateRequest,
) -> DocumentationGenerateResponse:
    markdown, missing = _render_draft(db, payload)
    write_res = write_documentation_file(
        db,
        DocumentationFileWriteRequest(
            project_id=payload.project_id,
            file_path=payload.destination_path,
            content=markdown,
            confirm_overwrite=payload.confirm_overwrite,
        ),
        create_only=True,
    )
    return DocumentationGenerateResponse(
        project_id=payload.project_id,
        template_type=payload.template_type,
        destination_path=write_res.file_path,
        generated_markdown=markdown,
        sanitized_html=write_res.sanitized_html or "",
        missing_fields=missing,
        saved=True,
    )
