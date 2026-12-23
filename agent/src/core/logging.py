"""Structured logging configuration with sensitive-token redaction."""

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SENSITIVE_PATTERNS = [
    re.compile(r"(Bearer\s+)[^\s,;]+", re.IGNORECASE),
    re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)([^@\s]+)(@)"),
    re.compile(
        r"(?i)(authorization|bearer|token|password|passwd|secret|api[_-]?key|credential)\s*[:=]\s*([^\s,;]+)"
    ),
]


def redact_log_text(raw: str) -> str:
    """Redact credentials, bearer JWTs, and connection string passwords from log lines."""
    text = str(raw or "")
    text = _SENSITIVE_PATTERNS[0].sub(r"\1[REDACTED]", text)
    text = _SENSITIVE_PATTERNS[1].sub(r"\1[REDACTED]\3", text)
    text = _SENSITIVE_PATTERNS[2].sub(r"\1=[REDACTED]", text)
    return text


_SENSITIVE_PATTERN = _SENSITIVE_PATTERNS[2]


class SensitiveDataFilter(logging.Filter):
    """Redact credential patterns across formatted log messages and arguments."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            formatted = record.getMessage()
        except Exception:
            formatted = str(record.msg)
        cleaned = redact_log_text(formatted)
        if cleaned != formatted or isinstance(record.msg, str):
            record.msg = cleaned
            record.args = ()
        return True


def configure_logging(log_dir: Path, log_level: str = "INFO") -> logging.Logger:
    """Configure root and application loggers with console and rotating file handlers."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "agent.log"

    level = getattr(logging, log_level.upper(), logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    root_logger = logging.getLogger("devstation")
    root_logger.setLevel(level)

    # Prevent duplicate handlers across reloads/tests.
    if root_logger.handlers:
        return root_logger

    redactor = SensitiveDataFilter()

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(redactor)

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    return root_logger
