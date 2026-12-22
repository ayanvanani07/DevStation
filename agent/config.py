"""Application configuration for the DevStation local FastAPI agent."""

import sys
from pathlib import Path
from typing import List, Optional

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


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_prefix="DEVSTATION_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DevStation Agent"
    app_version: str = "1.0.0-rc.1"
    api_version: str = "1.0.0"
    schema_version: str = "0013"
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
        """Return resolved log directory."""
        if self.db_path is not None or self.data_dir != default_data_dir():
            # Keep isolated test logs separate when tests override data_dir/log_dir
            return Path(self.log_dir).expanduser().resolve()
        return Path(self.log_dir).expanduser().resolve()

    @property
    def database_url(self) -> str:
        """Return a SQLAlchemy SQLite connection URL."""
        return f"sqlite:///{self.resolved_db_path.as_posix()}"

    def ensure_directories(self) -> None:
        """Ensure runtime data, backup, and log directories exist."""
        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_backups_dir.mkdir(parents=True, exist_ok=True)
        Path(self.log_dir).mkdir(parents=True, exist_ok=True)


settings = Settings()
