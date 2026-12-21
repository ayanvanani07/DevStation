"""Application configuration for the DevStation local FastAPI agent."""

from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_data_dir() -> Path:
    """Return the user's DevStation runtime data directory outside the repository."""
    return Path.home() / ".devstation"


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_prefix="DEVSTATION_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DevStation Agent"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    ws_prefix: str = "/ws/v1"
    env: str = "development"

    # Loopback-only binding by default for security
    host: str = "127.0.0.1"
    port: int = 8765
    log_level: str = "INFO"

    # Runtime storage outside the Git repository
    data_dir: Path = Field(default_factory=default_data_dir)
    db_path: Optional[Path] = None
    log_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent / "logs")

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
    def database_url(self) -> str:
        """Return a SQLAlchemy SQLite connection URL."""
        return f"sqlite:///{self.resolved_db_path.as_posix()}"

    def ensure_directories(self) -> None:
        """Ensure runtime data and log directories exist."""
        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)
        Path(self.log_dir).mkdir(parents=True, exist_ok=True)


settings = Settings()
