"""Environment variable resolution (`{{var_name}}`) with scope precedence."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Set

_VAR_PATTERN = re.compile(r"\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}")


@dataclass
class VariableMap:
    """Resolved variable dictionary tracking which keys hold sensitive secrets."""

    values: Dict[str, str] = field(default_factory=dict)
    sensitive_keys: Set[str] = field(default_factory=set)

    def resolve_text(self, text: str) -> tuple[str, List[str], List[str]]:
        """Substitute `{{key}}` placeholders in `text`.

        Returns (resolved_text, unresolved_keys, used_sensitive_values).
        """
        if not text:
            return text, [], []

        unresolved: List[str] = []
        used_secrets: List[str] = []

        def _replace(match: re.Match[str]) -> str:
            key = match.group(1)
            if key in self.values:
                val = self.values[key]
                if key in self.sensitive_keys and val:
                    used_secrets.append(val)
                return val
            if key not in unresolved:
                unresolved.append(key)
            return match.group(0)

        resolved = _VAR_PATTERN.sub(_replace, text)
        return resolved, unresolved, used_secrets


def merge_variable_scopes(
    global_vars: Dict[str, tuple[str, bool]],
    env_vars: Dict[str, tuple[str, bool]],
    collection_vars: Dict[str, tuple[str, bool]],
) -> VariableMap:
    """Merge variable scopes with explicit precedence: global < environment < collection."""
    merged: Dict[str, str] = {}
    sensitive: Set[str] = set()

    for scope_dict in (global_vars, env_vars, collection_vars):
        for key, (val, is_sens) in scope_dict.items():
            merged[key] = val
            if is_sens:
                sensitive.add(key)
            else:
                sensitive.discard(key)

    return VariableMap(values=merged, sensitive_keys=sensitive)
