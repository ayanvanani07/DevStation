"""Tests for SQLite database initialization, tables, and session lifecycle."""

from sqlalchemy import inspect

from config import default_data_dir, settings
from database.connection import check_database_health, get_session_factory, init_database
from src.models.system import AgentSession, AppSetting


def test_default_data_dir_points_to_user_profile():
    data_dir = default_data_dir()
    assert data_dir.name == ".devstation"
    assert str(data_dir.parent) != str(settings.log_dir.parent)


def test_database_initialization_creates_tables(isolated_env):
    engine = init_database(f"sqlite:///{isolated_env.as_posix()}")
    assert isolated_env.exists()

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert "app_settings" in tables
    assert "agent_sessions" in tables

    health = check_database_health()
    assert health["connected"] is True
    assert health["dialect"] == "sqlite"


def test_database_session_can_persist_models(isolated_env):
    init_database(f"sqlite:///{isolated_env.as_posix()}")
    SessionLocal = get_session_factory()

    with SessionLocal() as db:
        db.add(AppSetting(key="theme", value="monochrome-dark", category="ui"))
        db.add(
            AgentSession(
                session_id="test-session-1",
                host="127.0.0.1",
                port=8765,
                pid=1234,
                status="running",
            )
        )
        db.commit()

    with SessionLocal() as db:
        setting = db.query(AppSetting).filter_by(key="theme").one()
        session = db.query(AgentSession).filter_by(session_id="test-session-1").one()
        assert setting.value == "monochrome-dark"
        assert session.port == 8765
