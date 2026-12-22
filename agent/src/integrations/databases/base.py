"""Database adapter abstractions, SQL statement security analysis, path validation, and active query registry."""

from __future__ import annotations

import os
import re
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, time as dt_time
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from src.utils.path_security import normalize_path_key

SUPPORTED_DB_TYPES = {"sqlite", "postgresql", "mysql"}
_ALLOWED_SQLITE_EXTENSIONS = {".db", ".sqlite", ".sqlite3", ".db3", ".s3db"}
MAX_QUERY_ROWS = 5000
MAX_PAGE_SIZE = 500
MAX_CELL_TEXT_CHARS = 2000
MAX_CELL_BINARY_PREVIEW = 32
DEFAULT_QUERY_TIMEOUT = 15.0
MIN_QUERY_TIMEOUT = 1.0
MAX_QUERY_TIMEOUT = 120.0

_DESTRUCTIVE_VERBS = {"DROP", "TRUNCATE", "ALTER", "DELETE", "UPDATE", "REPLACE", "DETACH"}
_WRITE_VERBS = _DESTRUCTIVE_VERBS | {"INSERT", "CREATE", "ATTACH", "VACUUM", "REINDEX"}
_READ_VERBS = {"SELECT", "PRAGMA", "EXPLAIN", "SHOW", "DESCRIBE", "DESC", "VALUES"}


class DatabaseIntegrationError(RuntimeError):
    """Structured error raised by database adapters and validators."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        requires_confirmation: bool = False,
        driver_install_hint: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.requires_confirmation = requires_confirmation
        self.driver_install_hint = driver_install_hint


@dataclass
class ConnectionConfig:
    """Resolved connection configuration passed into database adapters."""

    connection_id: Optional[int]
    name: str
    database_type: str
    host: Optional[str] = None
    port: Optional[int] = None
    database_name: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    sqlite_file_path: Optional[str] = None
    ssl_configuration: Dict[str, Any] = field(default_factory=dict)
    is_read_only: bool = False


@dataclass
class SqlAnalysisResult:
    """Result of analyzing a single user-supplied SQL statement."""

    normalized_sql: str
    primary_verb: str
    is_read_query: bool
    is_write_query: bool
    is_destructive: bool
    destructive_reason: Optional[str] = None


@dataclass
class QueryExecutionOutput:
    """Tabular or DDL/DML result returned by a database adapter."""

    columns: List[Dict[str, Optional[str]]]
    rows: List[List[Any]]
    row_count: int
    total_rows_fetched: int
    affected_rows: Optional[int]
    has_result_set: bool
    truncated: bool
    duration_ms: float


# ---------------------------------------------------------------------------
# Credential redaction & SQLite path safety
# ---------------------------------------------------------------------------


def redact_database_error(text: str, secret: Optional[str] = None) -> str:
    """Strip secrets and URI passwords from database error messages or strings."""
    cleaned = str(text or "")
    if secret and len(secret) >= 2:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = re.sub(
        r"([a-zA-Z0-9_+.-]+://[^:\s/@]+:)([^@\s]+)(@)",
        r"\1[REDACTED]\3",
        cleaned,
    )
    cleaned = re.sub(
        r"(?i)(password|pwd|pass)\s*=\s*('[^']*'|\"[^\"]*\"|[^\s;]+)",
        r"\1=[REDACTED]",
        cleaned,
    )
    return cleaned


def _protected_system_roots() -> Set[str]:
    roots: Set[Path] = {
        Path.home(),
        Path("/"),
        Path("/bin"),
        Path("/sbin"),
        Path("/usr"),
        Path("/etc"),
        Path("/var"),
        Path("/System"),
        Path("/Library"),
    }
    for env_key in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        val = os.environ.get(env_key)
        if val:
            roots.add(Path(val))
    return {normalize_path_key(p) for p in roots if p.exists()}


def validate_sqlite_path(
    raw_path: str,
    *,
    require_existing: bool = True,
) -> Path:
    """Validate SQLite database file path against protected OS roots and unsafe paths."""
    cleaned = (raw_path or "").strip()
    if not cleaned:
        raise DatabaseIntegrationError("SQLite database file path cannot be empty.")

    try:
        resolved = Path(cleaned).expanduser().resolve()
    except OSError as exc:
        raise DatabaseIntegrationError(f"Invalid SQLite file path: {exc}") from exc

    if resolved == resolved.parent:
        raise DatabaseIntegrationError("SQLite path cannot point to a drive or filesystem root.")

    norm_key = normalize_path_key(resolved)
    norm_parent = normalize_path_key(resolved.parent)
    protected = _protected_system_roots()

    for root_key in protected:
        # Reject direct match on user home or Windows/system directories; allow subdirectories of user home
        # EXCEPT Windows system directories cleanly rejected as prefixes.
        if norm_key == root_key or norm_parent == normalize_path_key(Path(os.environ.get("SystemRoot", "C:\\Windows"))):
            raise DatabaseIntegrationError(
                f"SQLite database cannot reside in protected OS/user-root location: {resolved}",
                status_code=403,
            )
        # Disallow anything inside ProgramFiles / SystemRoot / WINDIR / ProgramData / /etc / /usr
        if root_key != normalize_path_key(Path.home()) and (
            norm_key == root_key or norm_key.startswith(root_key + os.sep)
        ):
            raise DatabaseIntegrationError(
                f"SQLite database path inside protected system folder is forbidden: {resolved}",
                status_code=403,
            )

    if resolved.suffix.lower() not in _ALLOWED_SQLITE_EXTENSIONS:
        allowed_str = ", ".join(sorted(_ALLOWED_SQLITE_EXTENSIONS))
        raise DatabaseIntegrationError(
            f"Unsupported SQLite file extension '{resolved.suffix or 'none'}'. Expected one of: {allowed_str}"
        )

    if require_existing:
        if not resolved.exists():
            raise DatabaseIntegrationError(f"SQLite database file does not exist: {resolved}")
        if not resolved.is_file():
            raise DatabaseIntegrationError(f"SQLite path is not a file: {resolved}")
    elif resolved.exists() and not resolved.is_file():
        raise DatabaseIntegrationError(f"SQLite path is not a file: {resolved}")

    return resolved


# ---------------------------------------------------------------------------
# SQL parsing, multi-statement guard, destructive confirmation, formatting
# ---------------------------------------------------------------------------


def _split_sql_statements(sql: str) -> List[str]:
    """Split SQL text into statements while honoring quotes, dollar-quotes, and comments."""
    statements: List[str] = []
    buf: List[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    in_backtick = False
    in_line_comment = False
    in_block_comment = False
    dollar_tag: Optional[str] = None

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        if in_line_comment:
            buf.append(ch)
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue

        if in_block_comment:
            buf.append(ch)
            if ch == "*" and nxt == "/":
                buf.append("/")
                i += 2
                in_block_comment = False
                continue
            i += 1
            continue

        if dollar_tag is not None:
            if sql.startswith(dollar_tag, i):
                buf.append(dollar_tag)
                i += len(dollar_tag)
                dollar_tag = None
                continue
            buf.append(ch)
            i += 1
            continue

        if in_single:
            buf.append(ch)
            if ch == "'" and nxt == "'":
                buf.append("'")
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
            continue

        if in_double:
            buf.append(ch)
            if ch == '"' and nxt == '"':
                buf.append('"')
                i += 2
                continue
            if ch == '"':
                in_double = False
            i += 1
            continue

        if in_backtick:
            buf.append(ch)
            if ch == "`" and nxt == "`":
                buf.append("`")
                i += 2
                continue
            if ch == "`":
                in_backtick = False
            i += 1
            continue

        # Comment starts outside quotes
        if ch == "-" and nxt == "-":
            buf.append("--")
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            buf.append("/*")
            in_block_comment = True
            i += 2
            continue

        # Quote starts
        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue
        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue
        if ch == "`":
            in_backtick = True
            buf.append(ch)
            i += 1
            continue
        if ch == "$":
            match = re.match(r"\$[A-Za-z0-9_]*\$", sql[i:])
            if match:
                dollar_tag = match.group(0)
                buf.append(dollar_tag)
                i += len(dollar_tag)
                continue

        if ch == ";":
            stmt = "".join(buf).strip()
            if _strip_comments(stmt):
                statements.append(stmt)
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    trailing = "".join(buf).strip()
    if _strip_comments(trailing):
        statements.append(trailing)
    return statements


def _strip_comments(sql: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    return no_line.strip()


def _strip_string_literals_and_comments(sql: str) -> str:
    out: List[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            while i < n and sql[i] != "\n":
                i += 1
            out.append(" ")
        elif ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i += 2
            out.append(" ")
        elif ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(" '' ")
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def analyze_sql_statement(raw_sql: str) -> SqlAnalysisResult:
    """Validate single-statement constraint and inspect statement type / destructiveness."""
    cleaned = (raw_sql or "").strip()
    if not cleaned:
        raise DatabaseIntegrationError("SQL query cannot be empty.")

    statements = _split_sql_statements(cleaned)
    if not statements:
        raise DatabaseIntegrationError("SQL query contains no executable statement.")
    if len(statements) > 1:
        raise DatabaseIntegrationError(
            "Multi-statement SQL execution is blocked to prevent accidental batch mutations. "
            "Execute one SQL statement at a time.",
            status_code=400,
        )

    stmt = statements[0]
    stripped = _strip_string_literals_and_comments(stmt).strip()
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", stripped.upper())
    if not tokens:
        raise DatabaseIntegrationError("Unable to identify SQL command verb.")

    primary_verb = tokens[0]

    # Check CTEs (WITH ... SELECT / DELETE / UPDATE / INSERT)
    effective_verbs: Set[str] = {primary_verb}
    if primary_verb == "WITH":
        for tok in tokens:
            if tok in _WRITE_VERBS:
                effective_verbs.add(tok)

    destructive_hits = effective_verbs & _DESTRUCTIVE_VERBS
    is_destructive = bool(destructive_hits)
    is_write = bool(effective_verbs & _WRITE_VERBS)
    is_read = (primary_verb in _READ_VERBS or primary_verb == "WITH") and not is_write

    reason: Optional[str] = None
    if is_destructive:
        hit_label = ", ".join(sorted(destructive_hits))
        if "DELETE" in destructive_hits and "WHERE" not in tokens:
            reason = f"{hit_label} without a WHERE clause will remove all rows in the target table."
        elif "UPDATE" in destructive_hits and "WHERE" not in tokens:
            reason = f"{hit_label} without a WHERE clause will modify every row in the target table."
        else:
            reason = f"{hit_label} statement can permanently modify or remove database structure or data."

    return SqlAnalysisResult(
        normalized_sql=stmt,
        primary_verb=primary_verb,
        is_read_query=is_read,
        is_write_query=is_write,
        is_destructive=is_destructive,
        destructive_reason=reason,
    )


def format_sql_text(sql: str) -> str:
    """Apply clean structural newline/indentation formatting to SQL text."""
    text = (sql or "").strip()
    if not text:
        return ""

    # Normalize excessive horizontal whitespace outside string literals
    parts = re.split(r"('(?:''|[^'])*'|\"(?:\"\"|[^\"])*\")", text)
    keywords = (
        "SELECT",
        "FROM",
        "LEFT OUTER JOIN",
        "RIGHT OUTER JOIN",
        "FULL OUTER JOIN",
        "LEFT JOIN",
        "RIGHT JOIN",
        "INNER JOIN",
        "CROSS JOIN",
        "JOIN",
        "WHERE",
        "GROUP BY",
        "HAVING",
        "ORDER BY",
        "LIMIT",
        "OFFSET",
        "VALUES",
        "SET",
        "UNION ALL",
        "UNION",
    )
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(k) for k in keywords) + r")\b",
        flags=re.IGNORECASE,
    )

    rebuilt: List[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            rebuilt.append(part)
            continue
        collapsed = re.sub(r"\s+", " ", part)
        formatted = pattern.sub(lambda m: f"\n{m.group(1).upper()}", collapsed)
        rebuilt.append(formatted)

    joined = "".join(rebuilt).strip()
    lines = [line.strip() for line in joined.splitlines() if line.strip()]
    return "\n".join(lines)


def serialize_cell_value(value: Any) -> Any:
    """Convert DB driver cell types into bounded JSON-serializable representations."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, dt_time)):
        return value.isoformat()
    if isinstance(value, memoryview):
        value = value.tobytes()
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
        prefix = raw[:MAX_CELL_BINARY_PREVIEW].hex()
        suffix = "..." if len(raw) > MAX_CELL_BINARY_PREVIEW else ""
        return f"[BINARY {len(raw)} bytes: 0x{prefix}{suffix}]"
    if isinstance(value, str):
        if len(value) > MAX_CELL_TEXT_CHARS:
            return f"{value[:MAX_CELL_TEXT_CHARS]}... [truncated, {len(value)} chars]"
        return value
    text = str(value)
    if len(text) > MAX_CELL_TEXT_CHARS:
        return f"{text[:MAX_CELL_TEXT_CHARS]}... [truncated, {len(text)} chars]"
    return text


def quote_identifier(identifier: str, dialect: str) -> str:
    """Safely quote a table/schema/column identifier for metadata inspection queries."""
    if not identifier or "\x00" in identifier:
        raise DatabaseIntegrationError("Invalid SQL identifier.")
    if dialect == "mysql":
        escaped = identifier.replace("`", "``")
        return f"`{escaped}`"
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'


# ---------------------------------------------------------------------------
# Active query tracking for safe cancellation
# ---------------------------------------------------------------------------

_ACTIVE_QUERIES_LOCK = threading.Lock()
_ACTIVE_CANCELLATIONS: Dict[int, Callable[[], None]] = {}


def register_active_query(connection_id: Optional[int], cancel_fn: Callable[[], None]) -> None:
    if connection_id is None:
        return
    with _ACTIVE_QUERIES_LOCK:
        _ACTIVE_CANCELLATIONS[connection_id] = cancel_fn


def unregister_active_query(connection_id: Optional[int]) -> None:
    if connection_id is None:
        return
    with _ACTIVE_QUERIES_LOCK:
        _ACTIVE_CANCELLATIONS.pop(connection_id, None)


def cancel_active_query(connection_id: int) -> bool:
    with _ACTIVE_QUERIES_LOCK:
        fn = _ACTIVE_CANCELLATIONS.get(connection_id)
    if fn is None:
        return False
    fn()
    return True


def clamp_query_timeout(timeout_seconds: Optional[float]) -> float:
    val = DEFAULT_QUERY_TIMEOUT if timeout_seconds is None else float(timeout_seconds)
    return max(MIN_QUERY_TIMEOUT, min(MAX_QUERY_TIMEOUT, val))


def now_monotonic() -> float:
    return time.monotonic()


# ---------------------------------------------------------------------------
# Abstract DatabaseAdapter interface
# ---------------------------------------------------------------------------


class DatabaseAdapter(ABC):
    """Unified interface for SQLite, PostgreSQL, and MySQL database operations."""

    database_type: str = "base"

    @abstractmethod
    def check_driver(self) -> Tuple[bool, Optional[str], Optional[str]]:
        """Return (available, driver_version, install_hint)."""

    @abstractmethod
    def test_connection(self, config: ConnectionConfig, timeout_seconds: float = 10.0) -> Dict[str, Any]:
        """Verify connectivity and return server version / latency metadata."""

    @abstractmethod
    def list_schemas(self, config: ConnectionConfig) -> List[Dict[str, Any]]:
        """Return database schemas and object counts."""

    @abstractmethod
    def list_tables(
        self,
        config: ConnectionConfig,
        schema_name: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Return tables and views inside the target schema."""

    @abstractmethod
    def inspect_table(
        self,
        config: ConnectionConfig,
        table_name: str,
        schema_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return detailed columns, indexes, primary keys, foreign keys, constraints, and DDL."""

    @abstractmethod
    def execute_query(
        self,
        config: ConnectionConfig,
        sql: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        max_rows: int = 1000,
        timeout_seconds: float = DEFAULT_QUERY_TIMEOUT,
    ) -> QueryExecutionOutput:
        """Execute a validated single SQL statement with bounded rows and timeout."""
