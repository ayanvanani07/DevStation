"""Database CLI tool detectors (PostgreSQL, MySQL, SQLite)."""

from __future__ import annotations

import re
import sqlite3

from src.integrations.environment.base_detector import (
    BaseToolDetector,
    InstallationInfo,
    ToolDetection,
    find_executables,
    run_safe_command,
    utc_iso,
)

_VER_RE = re.compile(r"(\d+\.\d+(?:\.\d+)?)")


class PostgresDetector(BaseToolDetector):
    tool_id = "postgresql"
    display_name = "PostgreSQL"
    category = "database"
    docs_url = "https://www.postgresql.org/docs/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["psql"],
            fallback_paths=[
                r"%ProgramFiles%\PostgreSQL\17\bin\psql.exe",
                r"%ProgramFiles%\PostgreSQL\16\bin\psql.exe",
                r"%ProgramFiles%\PostgreSQL\15\bin\psql.exe",
            ],
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="PostgreSQL CLI (psql) was not found on PATH.",
                docs_url=self.docs_url,
            )

        res = run_safe_command([primary, "--version"], timeout=3.5)
        match = _VER_RE.search(res.combined_output)
        ver = match.group(1) if match else None
        if not res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=res.error or res.combined_output or "psql probe failed.",
                docs_url=self.docs_url,
            )
        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="available" if ver and in_path else "warning",
            diagnostic_message=f"PostgreSQL client {ver or ''} detected.".strip(),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            docs_url=self.docs_url,
        )


class MySqlDetector(BaseToolDetector):
    tool_id = "mysql"
    display_name = "MySQL"
    category = "database"
    docs_url = "https://dev.mysql.com/doc/"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(
            ["mysql"],
            fallback_paths=[
                r"%ProgramFiles%\MySQL\MySQL Server 8.4\bin\mysql.exe",
                r"%ProgramFiles%\MySQL\MySQL Server 8.0\bin\mysql.exe",
            ],
        )
        if not primary:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=False,
                health="missing",
                diagnostic_message="MySQL CLI (mysql) was not found on PATH.",
                docs_url=self.docs_url,
            )

        res = run_safe_command([primary, "--version"], timeout=3.5)
        match = _VER_RE.search(res.combined_output)
        ver = match.group(1) if match else None
        if not res.ok:
            return ToolDetection(
                tool_id=self.tool_id,
                display_name=self.display_name,
                category=self.category,
                installed=True,
                executable_path=primary,
                installation_source=found_list[0][1],
                in_path=in_path,
                health="error",
                diagnostic_message=res.error or res.combined_output or "mysql probe failed.",
                docs_url=self.docs_url,
            )
        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=True,
            version=ver,
            executable_path=primary,
            installation_source=found_list[0][1],
            in_path=in_path,
            detected_at=utc_iso(),
            health="available" if ver and in_path else "warning",
            diagnostic_message=f"MySQL client {ver or ''} detected.".strip(),
            installations=[
                InstallationInfo(executable_path=p, version=ver, source=s, in_path=ip)
                for p, s, ip in found_list
            ],
            docs_url=self.docs_url,
        )


class SqliteDetector(BaseToolDetector):
    tool_id = "sqlite"
    display_name = "SQLite"
    category = "database"
    docs_url = "https://www.sqlite.org/docs.html"

    def detect(self) -> ToolDetection:
        primary, found_list, in_path = find_executables(["sqlite3"])
        embedded_ver = sqlite3.sqlite_version

        if primary:
            res = run_safe_command([primary, "--version"], timeout=3.0)
            match = _VER_RE.search(res.combined_output)
            ver = match.group(1) if match else None
            if res.ok and ver:
                return ToolDetection(
                    tool_id=self.tool_id,
                    display_name=self.display_name,
                    category=self.category,
                    installed=True,
                    version=ver,
                    executable_path=primary,
                    installation_source=found_list[0][1],
                    in_path=in_path,
                    detected_at=utc_iso(),
                    health="available",
                    diagnostic_message=f"sqlite3 CLI {ver} is available.",
                    details={"python_embedded_sqlite": embedded_ver},
                    docs_url=self.docs_url,
                )

        return ToolDetection(
            tool_id=self.tool_id,
            display_name=self.display_name,
            category=self.category,
            installed=False,
            version=embedded_ver,
            installation_source="python_embedded",
            in_path=False,
            detected_at=utc_iso(),
            health="warning",
            diagnostic_message=(
                f"sqlite3 CLI is not installed on PATH; Python runtime includes SQLite {embedded_ver}."
            ),
            details={"python_embedded_sqlite": embedded_ver, "cli_installed": False},
            docs_url=self.docs_url,
        )
