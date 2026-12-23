"""Application configuration for the DevStation local FastAPI agent."""

import ipaddress
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_data_dir() -> Path:
    """Return the user's DevStation runtime data directory outside the repository."""
    return Path.home() / ".devstation"


def resolve_agent_root() -> Path:
    """Resolve the agent root directory across source runs and PyInstaller bundles."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def load_version_manifest() -> Dict[str, Any]:
    """Load the centralized DevStation version manifest cleanly across dev & packaged layouts."""
    candidates = [
        resolve_agent_root() / "version.json",
        resolve_agent_root().parent / "version.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except (OSError, json.JSONDecodeError):
                continue
    return {}


_MANIFEST = load_version_manifest()


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_prefix="DEVSTATION_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DevStation Agent"
    app_version: str = _MANIFEST.get("version", "1.0.0-rc.1")
    api_version: str = _MANIFEST.get("apiVersion", "1.0.0")
    schema_version: str = _MANIFEST.get("schemaVersion", "0016")
    api_prefix: str = "/api/v1"
    ws_prefix: str = "/ws/v1"
    env: str = "development"

    # Loopback-only binding by default for security
    host: str = "127.0.0.1"
    port: int = 8765
    log_level: str = "INFO"

    # Security & pairing controls
    require_auth: bool = False
    desktop_token: Optional[str] = None
    lan_enabled: bool = False
    access_token_ttl_seconds: int = 900  # 15 minutes
    refresh_token_ttl_seconds: int = 1209600  # 14 days
    pairing_code_ttl_seconds: int = 180  # 3 minutes
    allowed_web_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )

    # Optional release manifest HTTPS URL (blank = local offline mode)
    update_manifest_url: Optional[str] = None
    backup_retention_count: int = 10

    # Runtime storage outside the Git repository
    data_dir: Path = Field(default_factory=default_data_dir)
    db_path: Optional[Path] = None
    log_dir: Path = Field(default_factory=lambda: default_data_dir() / "logs")

    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
            "null",
        ]
    )

    @property
    def effective_cors_origins(self) -> List[str]:
        """Return deduplicated allowed origins without wildcard entries."""
        combined = []
        for origin in list(self.cors_origins) + list(self.allowed_web_origins):
            clean = str(origin or "").strip().rstrip("/")
            if clean and clean != "*" and clean not in combined:
                combined.append(clean)
        return combined

    @property
    def resolved_db_path(self) -> Path:
        """Return the resolved SQLite database file path."""
        if self.db_path is not None:
            return Path(self.db_path).expanduser().resolve()
        return (Path(self.data_dir).expanduser().resolve()) / "devstation.db"

    @property
    def resolved_data_dir(self) -> Path:
        """Return the directory containing the SQLite database."""
        return self.resolved_db_path.parent

    @property
    def resolved_backups_dir(self) -> Path:
        """Return the user backups directory inside data_dir."""
        return self.resolved_data_dir / "backups"

    @property
    def resolved_log_dir(self) -> Path:
        """Return resolved log directory, following custom data_dir unless log_dir is overridden."""
        configured_log = Path(self.log_dir).expanduser().resolve()
        default_log = (default_data_dir() / "logs").expanduser().resolve()
        default_root = default_data_dir().expanduser().resolve()
        if configured_log == default_log and (
            self.db_path is not None or Path(self.data_dir).expanduser().resolve() != default_root
        ):
            return (self.resolved_data_dir / "logs").resolve()
        return configured_log

    @property
    def database_url(self) -> str:
        """Return a SQLAlchemy SQLite connection URL."""
        return f"sqlite:///{self.resolved_db_path.as_posix()}"

    def ensure_directories(self) -> None:
        """Ensure runtime data, backup, and log directories exist."""
        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_backups_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_log_dir.mkdir(parents=True, exist_ok=True)

    def validate_startup_config(self) -> None:
        """Fail fast on invalid or unsafe startup configuration."""
        allowed_envs = {"development", "testing", "staging", "production"}
        env_norm = str(self.env or "").strip().lower()
        if env_norm not in allowed_envs:
            raise ValueError(
                f"Invalid DEVSTATION_ENV '{self.env}'. Must be one of: {', '.join(sorted(allowed_envs))}."
            )

        if not (1 <= int(self.port) <= 65535):
            raise ValueError(f"Invalid DEVSTATION_PORT '{self.port}'. Must be between 1 and 65535.")

        if int(self.backup_retention_count) < 1:
            raise ValueError("DEVSTATION_BACKUP_RETENTION_COUNT must be >= 1.")

        manifest_url = (self.update_manifest_url or "").strip()
        if manifest_url and not manifest_url.startswith("https://"):
            raise ValueError("DEVSTATION_UPDATE_MANIFEST_URL must start with https://.")

        for raw_origin in list(self.cors_origins) + list(self.allowed_web_origins):
            clean = str(raw_origin or "").strip().rstrip("/")
            if not clean:
                continue
            if clean == "*":
                raise ValueError("Wildcard '*' is forbidden in CORS/allowed_web_origins configuration.")
            if clean != "null":
                parsed = urlparse(clean)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    raise ValueError(f"Invalid web origin configured: '{raw_origin}'.")

        host_clean = str(self.host or "").strip().lower()
        is_loopback = host_clean in {"127.0.0.1", "localhost", "::1"}
        if not is_loopback:
            try:
                is_loopback = ipaddress.ip_address(host_clean).is_loopback
            except ValueError:
                is_loopback = False

        if env_norm == "production" and not is_loopback and not self.require_auth:
            raise ValueError(
                "Refusing to start in production on non-loopback host without DEVSTATION_REQUIRE_AUTH=true."
            )


settings = Settings()
