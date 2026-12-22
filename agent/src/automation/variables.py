"""Safe variable validation, DPAPI secret resolution, substitution, and output redaction."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Tuple

from sqlalchemy.orm import Session

from src.automation.context import ExecutionContext
from src.integrations.quality.base import redact_quality_output
from src.models.automation import AutomationVariable
from src.utils.secret_vault import resolve_secret

_VAR_REF_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
_SAFE_TOKEN_RE = re.compile(
    r"^(project\.(id|name|path)|workflow\.(id|name)|execution\.id|vars\.[A-Za-z_][A-Za-z0-9_]*|steps\.[A-Za-z0-9_]+\.[A-Za-z0-9_]+)$"
)


class VariableValidationError(ValueError):
    """Raised when a workflow variable expression or key is unsafe or unsupported."""


def validate_variable_key(key: str) -> str:
    cleaned = (key or "").strip()
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", cleaned):
        raise VariableValidationError(
            f"Invalid variable key '{key}'. Use alphanumeric/underscore identifiers starting with a letter."
        )
    return cleaned


def extract_variable_references(obj: Any) -> List[str]:
    refs: List[str] = []
    if isinstance(obj, str):
        for m in _VAR_REF_RE.finditer(obj):
            refs.append(m.group(1).strip())
    elif isinstance(obj, list):
        for item in obj:
            refs.extend(extract_variable_references(item))
    elif isinstance(obj, dict):
        for val in obj.values():
            refs.extend(extract_variable_references(val))
    return refs


def validate_variable_references(config: Any, defined_var_keys: Iterable[str]) -> List[str]:
    """Ensure all `{{ ... }}` placeholders match strictly permitted static paths (no eval/code)."""
    errors: List[str] = []
    allowed_keys = set(defined_var_keys)

    for ref in extract_variable_references(config):
        if not _SAFE_TOKEN_RE.match(ref):
            errors.append(
                f"Disallowed or invalid variable expression '{{{{{ref}}}}}'. Only static project/workflow/vars/steps references are allowed."
            )
            continue
        if ref.startswith("vars."):
            var_name = ref.split(".", 1)[1]
            if var_name not in allowed_keys:
                errors.append(f"Undefined workflow variable reference '{{{{vars.{var_name}}}}}'.")
    return errors


def load_workflow_variables(
    db: Session,
    variables: Iterable[AutomationVariable],
) -> Tuple[Dict[str, Any], List[str]]:
    """Resolve stored workflow variables (decrypting DPAPI secrets into memory without logging them)."""
    resolved: Dict[str, Any] = {}
    secrets: List[str] = []

    for var in variables:
        if var.is_sensitive:
            secret_val = resolve_secret(db, var.credential_reference) if var.credential_reference else None
            if secret_val:
                resolved[var.key] = secret_val
                secrets.append(secret_val)
            else:
                resolved[var.key] = ""
        else:
            raw = var.value or ""
            if var.value_type == "number":
                try:
                    resolved[var.key] = float(raw) if "." in raw else int(raw)
                except ValueError:
                    resolved[var.key] = raw
            elif var.value_type == "boolean":
                resolved[var.key] = raw.strip().lower() in ("true", "1", "yes")
            else:
                resolved[var.key] = raw

    return resolved, secrets


def _lookup_reference(ref: str, ctx: ExecutionContext) -> str:
    if ref == "project.id":
        return str(ctx.project_id or "")
    if ref == "project.name":
        return str(ctx.project_name or "")
    if ref == "project.path":
        return str(ctx.project_path or "")
    if ref == "workflow.id":
        return str(ctx.workflow_id)
    if ref == "workflow.name":
        return ctx.workflow_name
    if ref == "execution.id":
        return str(ctx.execution_id)
    if ref.startswith("vars."):
        k = ref.split(".", 1)[1]
        if k not in ctx.variables:
            raise VariableValidationError(f"Missing workflow variable '{k}'.")
        return str(ctx.variables[k])
    if ref.startswith("steps."):
        _, slug, field_name = ref.split(".", 2)
        step_out = ctx.step_outputs.get(slug)
        if step_out is None:
            raise VariableValidationError(f"Referenced step output '{slug}' has not run yet.")
        if field_name == "exit_code":
            return "" if step_out.exit_code is None else str(step_out.exit_code)
        if field_name == "stdout":
            return step_out.stdout
        if field_name == "stderr":
            return step_out.stderr
        if field_name == "status":
            return step_out.status
        return str(step_out.data.get(field_name, ""))
    raise VariableValidationError(f"Unsupported variable reference '{ref}'.")


def resolve_config_variables(obj: Any, ctx: ExecutionContext) -> Any:
    """Safely substitute allowlisted `{{...}}` tokens inside step configs before execution."""
    if isinstance(obj, str):
        return _VAR_REF_RE.sub(lambda m: _lookup_reference(m.group(1).strip(), ctx), obj)
    if isinstance(obj, list):
        return [resolve_config_variables(item, ctx) for item in obj]
    if isinstance(obj, dict):
        return {k: resolve_config_variables(v, ctx) for k, v in obj.items()}
    return obj


def redact_automation_text(text: Optional[str], secret_values: Iterable[str]) -> str:
    """Mask sensitive workflow variable values alongside generic credential patterns."""
    cleaned = redact_quality_output(text)
    for sec in secret_values:
        if sec and len(sec) >= 3:
            cleaned = cleaned.replace(sec, "[REDACTED]")
    return cleaned


def redact_dict_for_display(data: Any, secret_values: Iterable[str]) -> Any:
    if isinstance(data, str):
        return redact_automation_text(data, secret_values)
    if isinstance(data, list):
        return [redact_dict_for_display(item, secret_values) for item in data]
    if isinstance(data, dict):
        out: Dict[str, Any] = {}
        for k, v in data.items():
            low = str(k).lower()
            if any(frag in low for frag in ("token", "secret", "password", "credential", "api_key")):
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_dict_for_display(v, secret_values)
        return out
    return data
