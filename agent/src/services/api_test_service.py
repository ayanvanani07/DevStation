"""Declarative HTTP response assertion evaluator (never executes scripts)."""

from __future__ import annotations

import json
import re
from typing import Any, List, Optional, Tuple

from src.integrations.http.response_parser import ParsedHttpResponse
from src.schema.api_request_schema import AssertionRuleSchema
from src.schema.api_response_schema import AssertionResultSchema, AssertionsSummarySchema

_INDEX_RE = re.compile(r"^([^\[\]]+)\[(\d+)\]$")


def _lookup_json_path(data: Any, path_expr: str) -> Tuple[bool, Any]:
    """Traverse dot/bracket JSON paths such as `data.items[0].status` safely."""
    current = data
    for raw_part in (path_expr or "").split("."):
        part = raw_part.strip()
        if not part:
            continue
        idx_match = _INDEX_RE.match(part)
        if idx_match:
            key, idx_str = idx_match.group(1), idx_match.group(2)
            if not isinstance(current, dict) or key not in current:
                return False, None
            current = current[key]
            idx = int(idx_str)
            if not isinstance(current, list) or idx >= len(current):
                return False, None
            current = current[idx]
        else:
            if isinstance(current, dict) and part in current:
                current = current[part]
            elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
                current = current[int(part)]
            else:
                return False, None
    return True, current


def _json_type_name(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "boolean"
    if isinstance(val, (int, float)):
        return "number"
    if isinstance(val, str):
        return "string"
    if isinstance(val, list):
        return "array"
    if isinstance(val, dict):
        return "object"
    return type(val).__name__


def evaluate_assertions(
    assertions: List[AssertionRuleSchema],
    response: ParsedHttpResponse,
) -> Optional[AssertionsSummarySchema]:
    """Evaluate enabled declarative assertions against an HTTP response."""
    active_rules = [a for a in assertions if a.enabled]
    if not active_rules:
        return None

    parsed_json: Any = None
    json_loaded = False
    if response.is_json and response.raw_body is not None:
        try:
            parsed_json = json.loads(response.raw_body)
            json_loaded = True
        except json.JSONDecodeError:
            json_loaded = False

    results: List[AssertionResultSchema] = []
    for rule in active_rules:
        rtype = rule.type
        target = (rule.target or "").strip()
        expected = (rule.expected or "").strip()

        if rtype == "status_code":
            actual_str = str(response.status_code)
            passed = actual_str == expected
            results.append(
                AssertionResultSchema(
                    type=rtype,
                    target="status_code",
                    expected=expected,
                    actual=actual_str,
                    passed=passed,
                    message=f"Status code is {actual_str} (expected {expected}).",
                )
            )

        elif rtype == "response_time_ms":
            try:
                threshold = float(expected)
                passed = response.duration_ms <= threshold
                msg = f"Response time {response.duration_ms:.1f} ms <= {threshold:.1f} ms."
            except ValueError:
                passed = False
                msg = f"Invalid response_time_ms threshold '{expected}'."
            results.append(
                AssertionResultSchema(
                    type=rtype,
                    target="duration_ms",
                    expected=expected,
                    actual=f"{response.duration_ms:.2f}",
                    passed=passed,
                    message=msg,
                )
            )

        elif rtype == "header_exists":
            header_map = {h["key"].lower(): h["value"] for h in response.headers}
            found = target.lower() in header_map
            results.append(
                AssertionResultSchema(
                    type=rtype,
                    target=target,
                    expected="present",
                    actual=header_map.get(target.lower(), "missing"),
                    passed=found,
                    message=(
                        f"Header '{target}' is present."
                        if found
                        else f"Header '{target}' is missing."
                    ),
                )
            )

        elif rtype in {"json_field_exists", "json_field_equals", "json_field_type"}:
            if not json_loaded:
                results.append(
                    AssertionResultSchema(
                        type=rtype,
                        target=target,
                        expected=expected or "present",
                        actual="non-json",
                        passed=False,
                        message="Response body is not valid JSON.",
                    )
                )
                continue

            exists, val = _lookup_json_path(parsed_json, target)
            if rtype == "json_field_exists":
                results.append(
                    AssertionResultSchema(
                        type=rtype,
                        target=target,
                        expected="exists",
                        actual="present" if exists else "missing",
                        passed=exists,
                        message=(
                            f"JSON field '{target}' exists."
                            if exists
                            else f"JSON field '{target}' was not found."
                        ),
                    )
                )
            elif rtype == "json_field_equals":
                actual_str = (
                    json.dumps(val)
                    if isinstance(val, (dict, list))
                    else ("true" if val is True else "false" if val is False else str(val))
                ) if exists else "missing"
                passed = exists and (actual_str == expected or str(val) == expected)
                results.append(
                    AssertionResultSchema(
                        type=rtype,
                        target=target,
                        expected=expected,
                        actual=actual_str,
                        passed=passed,
                        message=(
                            f"JSON field '{target}' == '{actual_str}'."
                            if passed
                            else f"JSON field '{target}' was '{actual_str}', expected '{expected}'."
                        ),
                    )
                )
            else:
                actual_type = _json_type_name(val) if exists else "missing"
                passed = exists and actual_type == expected.lower()
                results.append(
                    AssertionResultSchema(
                        type=rtype,
                        target=target,
                        expected=expected.lower(),
                        actual=actual_type,
                        passed=passed,
                        message=(
                            f"JSON field '{target}' has type '{actual_type}'."
                            if passed
                            else f"JSON field '{target}' type was '{actual_type}', expected '{expected}'."
                        ),
                    )
                )

    passed_count = sum(1 for r in results if r.passed)
    return AssertionsSummarySchema(
        total=len(results),
        passed=passed_count,
        failed=len(results) - passed_count,
        results=results,
    )
