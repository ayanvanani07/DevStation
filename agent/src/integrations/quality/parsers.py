"""Structured parsers for test reports, coverage reports, linters, and type checkers."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ParsedTestResult:
    """Normalized test counts and failure findings from structured reports."""

    parsed_available: bool
    total_tests: Optional[int] = None
    passed_tests: Optional[int] = None
    failed_tests: Optional[int] = None
    skipped_tests: Optional[int] = None
    pending_tests: Optional[int] = None
    duration_seconds: Optional[float] = None
    findings: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ParsedCoverageData:
    """Normalized coverage summary and file-level metrics."""

    report_format: str
    report_path: str
    generated_at: datetime
    line_coverage: Optional[float] = None
    statement_coverage: Optional[float] = None
    branch_coverage: Optional[float] = None
    function_coverage: Optional[float] = None
    covered_lines: Optional[int] = None
    total_lines: Optional[int] = None
    file_breakdown: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class NormalizedFinding:
    """Normalized lint or type-check diagnostic entry."""

    tool_name: str
    check_kind: str  # lint | typecheck
    file_path: Optional[str]
    line_number: Optional[int]
    column_number: Optional[int]
    severity: str  # Error | Warning | Information | Unknown
    rule_id: Optional[str]
    message: str
    suggestion: Optional[str] = None


def _rel_path(project_root: Optional[Path], raw_path: Optional[str]) -> Optional[str]:
    if not raw_path:
        return None
    if not project_root:
        return str(raw_path).replace("\\", "/")
    try:
        p = Path(raw_path)
        if p.is_absolute():
            return str(p.resolve().relative_to(project_root.resolve())).replace("\\", "/")
    except Exception:
        pass
    return str(raw_path).replace("\\", "/")


def parse_junit_xml(xml_text: str) -> ParsedTestResult:
    """Parse JUnit XML test suites (pytest --junitxml, vitest --reporter=junit, etc.)."""
    if not xml_text or not xml_text.strip():
        return ParsedTestResult(parsed_available=False)
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return ParsedTestResult(parsed_available=False)

    suites = [root] if root.tag == "testsuite" else root.findall(".//testsuite")
    if not suites and root.tag == "testsuites":
        suites = list(root)

    total = 0
    failures = 0
    errors = 0
    skipped = 0
    duration = 0.0
    findings: List[Dict[str, Any]] = []

    testcases = root.findall(".//testcase")
    if testcases:
        total = len(testcases)
        for tc in testcases:
            name = tc.attrib.get("name") or "unnamed_test"
            classname = tc.attrib.get("classname")
            full_name = f"{classname}::{name}" if classname else name
            file_path = tc.attrib.get("file")
            line_raw = tc.attrib.get("line")
            line_no = int(line_raw) if line_raw and line_raw.isdigit() else None

            fail_el = tc.find("failure")
            err_el = tc.find("error")
            skip_el = tc.find("skipped")
            if fail_el is not None:
                failures += 1
                findings.append(
                    {
                        "test_name": full_name[:255],
                        "file_path": file_path,
                        "line_number": line_no,
                        "severity": "Error",
                        "message": (fail_el.attrib.get("message") or (fail_el.text or "Test failed")).strip()[:1000],
                        "stack_trace": (fail_el.text or "").strip()[:8000] or None,
                    }
                )
            elif err_el is not None:
                errors += 1
                findings.append(
                    {
                        "test_name": full_name[:255],
                        "file_path": file_path,
                        "line_number": line_no,
                        "severity": "Error",
                        "message": (err_el.attrib.get("message") or (err_el.text or "Test error")).strip()[:1000],
                        "stack_trace": (err_el.text or "").strip()[:8000] or None,
                    }
                )
            elif skip_el is not None:
                skipped += 1
        for s in suites:
            try:
                duration += float(s.attrib.get("time", 0) or 0)
            except ValueError:
                pass
    elif suites:
        for s in suites:
            total += int(float(s.attrib.get("tests", 0) or 0))
            failures += int(float(s.attrib.get("failures", 0) or 0))
            errors += int(float(s.attrib.get("errors", 0) or 0))
            skipped += int(float(s.attrib.get("skipped", 0) or 0))
            try:
                duration += float(s.attrib.get("time", 0) or 0)
            except ValueError:
                pass
    else:
        return ParsedTestResult(parsed_available=False)

    failed_total = failures + errors
    passed = max(0, total - failed_total - skipped)
    return ParsedTestResult(
        parsed_available=True,
        total_tests=total,
        passed_tests=passed,
        failed_tests=failed_total,
        skipped_tests=skipped,
        pending_tests=0,
        duration_seconds=round(duration, 3) if duration else None,
        findings=findings,
    )


def parse_vitest_jest_json(json_text: str, project_root: Optional[Path] = None) -> ParsedTestResult:
    """Parse Vitest (`--reporter=json`) or Jest (`--json`) structured JSON output."""
    if not json_text or not json_text.strip():
        return ParsedTestResult(parsed_available=False)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError:
        return ParsedTestResult(parsed_available=False)
    if not isinstance(data, dict) or "numTotalTests" not in data:
        return ParsedTestResult(parsed_available=False)

    total = int(data.get("numTotalTests", 0))
    passed = int(data.get("numPassedTests", 0))
    failed = int(data.get("numFailedTests", 0))
    pending = int(data.get("numPendingTests", 0)) + int(data.get("numTodoTests", 0))
    skipped = pending

    findings: List[Dict[str, Any]] = []
    for suite in data.get("testResults") or []:
        if not isinstance(suite, dict):
            continue
        file_path = _rel_path(project_root, suite.get("name"))
        for assertion in suite.get("assertionResults") or []:
            if not isinstance(assertion, dict) or assertion.get("status") != "failed":
                continue
            msgs = assertion.get("failureMessages") or []
            trace = "\n".join(str(m) for m in msgs)[:8000] if msgs else None
            loc = assertion.get("location") if isinstance(assertion.get("location"), dict) else {}
            findings.append(
                {
                    "test_name": str(assertion.get("fullName") or assertion.get("title") or "failed test")[:255],
                    "file_path": file_path,
                    "line_number": loc.get("line") if isinstance(loc.get("line"), int) else None,
                    "severity": "Error",
                    "message": (str(msgs[0]).splitlines()[0] if msgs else "Assertion failed")[:1000],
                    "stack_trace": trace,
                }
            )
        if not suite.get("assertionResults") and suite.get("status") == "failed" and suite.get("message"):
            findings.append(
                {
                    "test_name": file_path or "Test suite failure",
                    "file_path": file_path,
                    "line_number": None,
                    "severity": "Error",
                    "message": str(suite.get("message")).splitlines()[0][:1000],
                    "stack_trace": str(suite.get("message"))[:8000],
                }
            )

    return ParsedTestResult(
        parsed_available=True,
        total_tests=total,
        passed_tests=passed,
        failed_tests=failed,
        skipped_tests=skipped,
        pending_tests=pending,
        findings=findings,
    )


def parse_coverage_json(report_path: Path, project_root: Optional[Path] = None) -> Optional[ParsedCoverageData]:
    """Parse Coverage.py JSON or Istanbul/Vitest coverage-summary.json."""
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None

    mtime = datetime.fromtimestamp(report_path.stat().st_mtime, tz=timezone.utc)
    rel_report = _rel_path(project_root, str(report_path)) or report_path.name

    # Coverage.py JSON format: has "totals" and "files"
    if "totals" in data and "files" in data and isinstance(data["totals"], dict):
        totals = data["totals"]
        covered_lines = int(totals.get("covered_lines", 0) or 0)
        num_statements = int(totals.get("num_statements", 0) or 0)
        line_cov = float(totals.get("percent_covered", 0.0)) if num_statements > 0 else 0.0
        num_branches = int(totals.get("num_branches", 0) or 0)
        covered_branches = int(totals.get("covered_branches", 0) or 0)
        branch_cov = round((covered_branches / num_branches) * 100, 2) if num_branches > 0 else None

        files_out: List[Dict[str, Any]] = []
        for fname, info in (data.get("files") or {}).items():
            if not isinstance(info, dict):
                continue
            summary = info.get("summary") or {}
            files_out.append(
                {
                    "file_path": _rel_path(project_root, fname),
                    "line_coverage": round(float(summary.get("percent_covered", 0.0)), 2),
                    "covered_lines": int(summary.get("covered_lines", 0) or 0),
                    "total_lines": int(summary.get("num_statements", 0) or 0),
                    "uncovered_lines": list(info.get("missing_lines") or [])[:100],
                }
            )
        return ParsedCoverageData(
            report_format="coverage.py-json",
            report_path=rel_report,
            generated_at=mtime,
            line_coverage=round(line_cov, 2),
            statement_coverage=round(line_cov, 2),
            branch_coverage=branch_cov,
            function_coverage=None,
            covered_lines=covered_lines,
            total_lines=num_statements,
            file_breakdown=files_out,
        )

    # Istanbul / Vitest / Jest coverage-summary.json: has "total"
    if "total" in data and isinstance(data["total"], dict):
        tot = data["total"]
        lines_t = tot.get("lines") or {}
        stmts_t = tot.get("statements") or {}
        branch_t = tot.get("branches") or {}
        func_t = tot.get("functions") or {}

        files_out = []
        for fname, metrics in data.items():
            if fname == "total" or not isinstance(metrics, dict):
                continue
            fl = metrics.get("lines") or {}
            files_out.append(
                {
                    "file_path": _rel_path(project_root, fname),
                    "line_coverage": fl.get("pct"),
                    "covered_lines": fl.get("covered"),
                    "total_lines": fl.get("total"),
                    "uncovered_lines": [],
                }
            )
        return ParsedCoverageData(
            report_format="istanbul-summary-json",
            report_path=rel_report,
            generated_at=mtime,
            line_coverage=lines_t.get("pct"),
            statement_coverage=stmts_t.get("pct"),
            branch_coverage=branch_t.get("pct"),
            function_coverage=func_t.get("pct"),
            covered_lines=lines_t.get("covered"),
            total_lines=lines_t.get("total"),
            file_breakdown=files_out,
        )

    return None


def parse_cobertura_xml(report_path: Path, project_root: Optional[Path] = None) -> Optional[ParsedCoverageData]:
    """Parse Cobertura XML (`coverage.xml`)."""
    try:
        root = ET.fromstring(report_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ET.ParseError):
        return None
    if root.tag != "coverage":
        return None

    mtime = datetime.fromtimestamp(report_path.stat().st_mtime, tz=timezone.utc)
    rel_report = _rel_path(project_root, str(report_path)) or report_path.name

    line_rate = root.attrib.get("line-rate")
    branch_rate = root.attrib.get("branch-rate")
    lines_valid = int(float(root.attrib.get("lines-valid", 0) or 0))
    lines_covered = int(float(root.attrib.get("lines-covered", 0) or 0))

    files_out: List[Dict[str, Any]] = []
    for cls in root.findall(".//class"):
        fname = cls.attrib.get("filename") or cls.attrib.get("name")
        if not fname:
            continue
        uncovered: List[int] = []
        covered_c = 0
        total_c = 0
        for ln in cls.findall("./lines/line"):
            total_c += 1
            hits = int(float(ln.attrib.get("hits", 0) or 0))
            num = ln.attrib.get("number")
            if hits > 0:
                covered_c += 1
            elif num and num.isdigit() and len(uncovered) < 100:
                uncovered.append(int(num))
        pct = round((covered_c / total_c) * 100, 2) if total_c > 0 else round(float(cls.attrib.get("line-rate", 0) or 0) * 100, 2)
        files_out.append(
            {
                "file_path": _rel_path(project_root, fname),
                "line_coverage": pct,
                "covered_lines": covered_c,
                "total_lines": total_c,
                "uncovered_lines": uncovered,
            }
        )

    return ParsedCoverageData(
        report_format="cobertura-xml",
        report_path=rel_report,
        generated_at=mtime,
        line_coverage=round(float(line_rate) * 100, 2) if line_rate is not None else None,
        statement_coverage=None,
        branch_coverage=round(float(branch_rate) * 100, 2) if branch_rate is not None else None,
        function_coverage=None,
        covered_lines=lines_covered or None,
        total_lines=lines_valid or None,
        file_breakdown=files_out,
    )


def parse_lcov(report_path: Path, project_root: Optional[Path] = None) -> Optional[ParsedCoverageData]:
    """Parse LCOV (`lcov.info`) reports accurately, distinguishing 0% from missing."""
    try:
        text = report_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if "SF:" not in text and "DA:" not in text:
        return None

    mtime = datetime.fromtimestamp(report_path.stat().st_mtime, tz=timezone.utc)
    rel_report = _rel_path(project_root, str(report_path)) or report_path.name

    files_out: List[Dict[str, Any]] = []
    cur_file: Optional[str] = None
    cur_lf = 0
    cur_lh = 0
    cur_uncovered: List[int] = []
    tot_lf = 0
    tot_lh = 0
    tot_brf = 0
    tot_brh = 0
    tot_fnf = 0
    tot_fnh = 0

    for line in text.splitlines():
        if line.startswith("SF:"):
            cur_file = line[3:].strip()
            cur_lf = 0
            cur_lh = 0
            cur_uncovered = []
        elif line.startswith("DA:"):
            parts = line[3:].split(",")
            if len(parts) >= 2 and parts[0].isdigit():
                lineno = int(parts[0])
                hits = int(parts[1]) if parts[1].isdigit() else 0
                if hits == 0 and len(cur_uncovered) < 100:
                    cur_uncovered.append(lineno)
        elif line.startswith("LF:"):
            cur_lf = int(line[3:].strip() or 0)
        elif line.startswith("LH:"):
            cur_lh = int(line[3:].strip() or 0)
        elif line.startswith("BRF:"):
            tot_brf += int(line[4:].strip() or 0)
        elif line.startswith("BRH:"):
            tot_brh += int(line[4:].strip() or 0)
        elif line.startswith("FNF:"):
            tot_fnf += int(line[4:].strip() or 0)
        elif line.startswith("FNH:"):
            tot_fnh += int(line[4:].strip() or 0)
        elif line.strip() == "end_of_record" and cur_file is not None:
            tot_lf += cur_lf
            tot_lh += cur_lh
            files_out.append(
                {
                    "file_path": _rel_path(project_root, cur_file),
                    "line_coverage": round((cur_lh / cur_lf) * 100, 2) if cur_lf > 0 else 0.0,
                    "covered_lines": cur_lh,
                    "total_lines": cur_lf,
                    "uncovered_lines": cur_uncovered,
                }
            )
            cur_file = None

    return ParsedCoverageData(
        report_format="lcov",
        report_path=rel_report,
        generated_at=mtime,
        line_coverage=round((tot_lh / tot_lf) * 100, 2) if tot_lf > 0 else None,
        statement_coverage=None,
        branch_coverage=round((tot_brh / tot_brf) * 100, 2) if tot_brf > 0 else None,
        function_coverage=round((tot_fnh / tot_fnf) * 100, 2) if tot_fnf > 0 else None,
        covered_lines=tot_lh,
        total_lines=tot_lf,
        file_breakdown=files_out,
    )


def discover_coverage_report(project_root: Path) -> Optional[ParsedCoverageData]:
    """Locate and parse the newest real coverage artifact in a project root."""
    candidates = [
        project_root / "coverage.json",
        project_root / "coverage" / "coverage-summary.json",
        project_root / "coverage-summary.json",
        project_root / "coverage.xml",
        project_root / "lcov.info",
        project_root / "coverage" / "lcov.info",
    ]
    existing = [p for p in candidates if p.is_file()]
    if not existing:
        return None
    existing.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for path in existing:
        if path.suffix == ".json":
            parsed = parse_coverage_json(path, project_root)
        elif path.suffix == ".xml":
            parsed = parse_cobertura_xml(path, project_root)
        else:
            parsed = parse_lcov(path, project_root)
        if parsed is not None:
            return parsed
    return None


_FLAKE8_RE = re.compile(r"^(.+?):(\d+):(\d+):\s*([A-Z]\d+)\s+(.+)$")
_TSC_RE = re.compile(r"^(.+?)\((\d+),(\d+)\):\s*(error|warning)\s+(TS\d+):\s*(.+)$")
_MYPY_RE = re.compile(r"^(.+?):(\d+):(?:(\d+):)?\s*(error|warning|note):\s*(.+?)(?:\s+\[([^\]]+)\])?$")
_GOVET_RE = re.compile(r"^(.+?\.go):(\d+):(?:(\d+):)?\s*(.+)$")


def _norm_sev(val: Any) -> str:
    s = str(val or "").strip().lower()
    if s in ("2", "error", "err", "fatal", "high"):
        return "Error"
    if s in ("1", "warning", "warn", "convention", "refactor"):
        return "Warning"
    if s in ("0", "info", "information", "note"):
        return "Information"
    return "Unknown"


def parse_lint_output(
    tool_id: str,
    stdout: str,
    stderr: str,
    project_root: Optional[Path] = None,
) -> List[NormalizedFinding]:
    """Parse real linter JSON/line outputs into normalized QualityFinding records."""
    findings: List[NormalizedFinding] = []
    combined = stdout.strip() or stderr.strip()
    if not combined:
        return findings

    if tool_id == "eslint":
        try:
            payload = json.loads(stdout)
            if isinstance(payload, list):
                for file_entry in payload:
                    if not isinstance(file_entry, dict):
                        continue
                    fp = _rel_path(project_root, file_entry.get("filePath"))
                    for msg in file_entry.get("messages") or []:
                        if not isinstance(msg, dict):
                            continue
                        fix = msg.get("fix")
                        findings.append(
                            NormalizedFinding(
                                tool_name="eslint",
                                check_kind="lint",
                                file_path=fp,
                                line_number=msg.get("line"),
                                column_number=msg.get("column"),
                                severity=_norm_sev(msg.get("severity")),
                                rule_id=msg.get("ruleId"),
                                message=str(msg.get("message") or ""),
                                suggestion="Auto-fixable with ESLint --fix" if fix else None,
                            )
                        )
                return findings
        except json.JSONDecodeError:
            pass

    if tool_id == "ruff":
        try:
            payload = json.loads(stdout)
            if isinstance(payload, list):
                for item in payload:
                    if not isinstance(item, dict):
                        continue
                    loc = item.get("location") or {}
                    fix = item.get("fix") or {}
                    findings.append(
                        NormalizedFinding(
                            tool_name="ruff",
                            check_kind="lint",
                            file_path=_rel_path(project_root, item.get("filename")),
                            line_number=loc.get("row"),
                            column_number=loc.get("column"),
                            severity="Error",
                            rule_id=item.get("code"),
                            message=str(item.get("message") or ""),
                            suggestion=fix.get("message") if isinstance(fix, dict) else None,
                        )
                    )
                return findings
        except json.JSONDecodeError:
            pass

    if tool_id == "pylint":
        try:
            payload = json.loads(stdout)
            items = payload.get("messages") if isinstance(payload, dict) else payload
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    findings.append(
                        NormalizedFinding(
                            tool_name="pylint",
                            check_kind="lint",
                            file_path=_rel_path(project_root, item.get("path")),
                            line_number=item.get("line"),
                            column_number=item.get("column"),
                            severity="Error" if str(item.get("type")).lower() in ("error", "fatal") else "Warning",
                            rule_id=item.get("message-id") or item.get("symbol"),
                            message=str(item.get("message") or ""),
                        )
                    )
                return findings
        except json.JSONDecodeError:
            pass

    if tool_id == "flake8":
        for line in combined.splitlines():
            m = _FLAKE8_RE.match(line.strip())
            if m:
                findings.append(
                    NormalizedFinding(
                        tool_name="flake8",
                        check_kind="lint",
                        file_path=_rel_path(project_root, m.group(1)),
                        line_number=int(m.group(2)),
                        column_number=int(m.group(3)),
                        severity="Warning" if m.group(4).startswith("W") else "Error",
                        rule_id=m.group(4),
                        message=m.group(5).strip(),
                    )
                )
        return findings

    if tool_id == "go-vet":
        for line in combined.splitlines():
            m = _GOVET_RE.match(line.strip())
            if m:
                findings.append(
                    NormalizedFinding(
                        tool_name="go-vet",
                        check_kind="lint",
                        file_path=_rel_path(project_root, m.group(1)),
                        line_number=int(m.group(2)),
                        column_number=int(m.group(3)) if m.group(3) else None,
                        severity="Error",
                        rule_id="go-vet",
                        message=m.group(4).strip(),
                    )
                )
        return findings

    if tool_id == "clippy":
        for line in stdout.splitlines():
            if not line.strip().startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("reason") != "compiler-message":
                continue
            msg = obj.get("message") or {}
            spans = msg.get("spans") or []
            primary = spans[0] if spans else {}
            code_obj = msg.get("code") or {}
            findings.append(
                NormalizedFinding(
                    tool_name="clippy",
                    check_kind="lint",
                    file_path=_rel_path(project_root, primary.get("file_name")),
                    line_number=primary.get("line_start"),
                    column_number=primary.get("column_start"),
                    severity=_norm_sev(msg.get("level")),
                    rule_id=code_obj.get("code"),
                    message=str(msg.get("message") or ""),
                )
            )
        return findings

    return findings


def parse_typecheck_output(
    tool_id: str,
    stdout: str,
    stderr: str,
    project_root: Optional[Path] = None,
) -> List[NormalizedFinding]:
    """Parse real TypeScript, mypy, Pyright, or PHPStan outputs into NormalizedFinding."""
    findings: List[NormalizedFinding] = []
    combined = f"{stdout}\n{stderr}".strip()
    if not combined:
        return findings

    if tool_id == "tsc":
        for line in combined.splitlines():
            m = _TSC_RE.match(line.strip())
            if m:
                findings.append(
                    NormalizedFinding(
                        tool_name="tsc",
                        check_kind="typecheck",
                        file_path=_rel_path(project_root, m.group(1)),
                        line_number=int(m.group(2)),
                        column_number=int(m.group(3)),
                        severity=_norm_sev(m.group(4)),
                        rule_id=m.group(5),
                        message=m.group(6).strip(),
                    )
                )
        return findings

    if tool_id == "mypy":
        # Try JSON lines first (`mypy --output json`), else text parser
        json_parsed = False
        for line in stdout.splitlines():
            if not line.strip().startswith("{"):
                continue
            try:
                obj = json.loads(line)
                json_parsed = True
                findings.append(
                    NormalizedFinding(
                        tool_name="mypy",
                        check_kind="typecheck",
                        file_path=_rel_path(project_root, obj.get("file")),
                        line_number=obj.get("line"),
                        column_number=obj.get("column"),
                        severity=_norm_sev(obj.get("severity")),
                        rule_id=obj.get("code"),
                        message=str(obj.get("message") or ""),
                    )
                )
            except json.JSONDecodeError:
                continue
        if json_parsed:
            return findings

        for line in combined.splitlines():
            m = _MYPY_RE.match(line.strip())
            if m:
                findings.append(
                    NormalizedFinding(
                        tool_name="mypy",
                        check_kind="typecheck",
                        file_path=_rel_path(project_root, m.group(1)),
                        line_number=int(m.group(2)),
                        column_number=int(m.group(3)) if m.group(3) else None,
                        severity=_norm_sev(m.group(4)),
                        rule_id=m.group(6),
                        message=m.group(5).strip(),
                    )
                )
        return findings

    if tool_id == "pyright":
        try:
            payload = json.loads(stdout)
            for diag in payload.get("generalDiagnostics") or []:
                if not isinstance(diag, dict):
                    continue
                rng = (diag.get("range") or {}).get("start") or {}
                findings.append(
                    NormalizedFinding(
                        tool_name="pyright",
                        check_kind="typecheck",
                        file_path=_rel_path(project_root, diag.get("file")),
                        line_number=(rng.get("line") + 1) if isinstance(rng.get("line"), int) else None,
                        column_number=(rng.get("character") + 1) if isinstance(rng.get("character"), int) else None,
                        severity=_norm_sev(diag.get("severity")),
                        rule_id=diag.get("rule"),
                        message=str(diag.get("message") or ""),
                    )
                )
            return findings
        except json.JSONDecodeError:
            pass

    if tool_id == "phpstan":
        try:
            payload = json.loads(stdout)
            for fp, info in (payload.get("files") or {}).items():
                if not isinstance(info, dict):
                    continue
                for msg in info.get("messages") or []:
                    findings.append(
                        NormalizedFinding(
                            tool_name="phpstan",
                            check_kind="typecheck",
                            file_path=_rel_path(project_root, fp),
                            line_number=msg.get("line"),
                            column_number=None,
                            severity="Error",
                            rule_id="phpstan",
                            message=str(msg.get("message") or ""),
                        )
                    )
            return findings
        except json.JSONDecodeError:
            pass

    return findings
