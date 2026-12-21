"""Pytest fixtures for isolated agent database and FastAPI TestClient testing."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

AGENT_ROOT = Path(__file__).resolve().parent.parent
if str(AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENT_ROOT))

from config import settings  # noqa: E402
from database.connection import configure_database  # noqa: E402
from main import create_app  # noqa: E402


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point agent storage and logging to an isolated temporary directory."""
    db_file = tmp_path / ".devstation" / "devstation.db"
    log_dir = tmp_path / "logs"

    monkeypatch.setattr(settings, "data_dir", db_file.parent)
    monkeypatch.setattr(settings, "db_path", db_file)
    monkeypatch.setattr(settings, "log_dir", log_dir)

    configure_database(f"sqlite:///{db_file.as_posix()}")
    return db_file


@pytest.fixture()
def client(isolated_env: Path):
    """Return a FastAPI TestClient running full lifespan startup and shutdown."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
