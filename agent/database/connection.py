"""SQLite database engine, session management, and initialization helpers."""

from pathlib import Path
from typing import Dict, Generator, Optional

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config import resolve_agent_root, settings
from database.base import Base


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Enable SQLite foreign keys and WAL mode for safer concurrent reads."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.close()


def create_sqlite_engine(database_url: str) -> Engine:
    """Create a configured SQLite SQLAlchemy engine."""
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
        future=True,
    )
    event.listen(engine, "connect", _configure_sqlite_pragmas)
    return engine


_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None


def configure_database(database_url: Optional[str] = None) -> Engine:
    """Initialize or reconfigure the module-level SQLAlchemy engine and session factory."""
    global _engine, _SessionLocal
    if database_url is None:
        settings.ensure_directories()
        database_url = settings.database_url
    else:
        if database_url.startswith("sqlite:///"):
            db_file = Path(database_url.replace("sqlite:///", "", 1))
            if str(db_file) != ":memory:":
                db_file.parent.mkdir(parents=True, exist_ok=True)

    if _engine is not None:
        _engine.dispose()

    _engine = create_sqlite_engine(database_url)
    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine, future=True)
    return _engine


def get_engine() -> Engine:
    """Return the active SQLAlchemy engine, configuring it on first use."""
    if _engine is None:
        return configure_database()
    return _engine


def get_session_factory() -> sessionmaker:
    """Return the active session factory."""
    if _SessionLocal is None:
        configure_database()
    assert _SessionLocal is not None
    return _SessionLocal


def _run_alembic_migrations(engine: Engine, database_url: str) -> None:
    """Apply Alembic migrations safely, stamping Phase 1 DBs that predate Alembic."""
    agent_root = resolve_agent_root()
    alembic_cfg = Config(str(agent_root / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(agent_root / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", database_url)
    alembic_cfg.attributes["skip_logging_config"] = True

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    if "alembic_version" not in existing_tables and "app_settings" in existing_tables:
        if "ai_tasks" in existing_tables:
            command.stamp(alembic_cfg, "0014")
        elif "ai_provider_configs" in existing_tables:
            command.stamp(alembic_cfg, "0013")
        elif "local_servers" in existing_tables:
            command.stamp(alembic_cfg, "0012")
        elif "paired_devices" in existing_tables:
            command.stamp(alembic_cfg, "0011")
        elif "monitoring_alerts" in existing_tables:
            command.stamp(alembic_cfg, "0010")
        elif "automation_workflows" in existing_tables:
            command.stamp(alembic_cfg, "0009")
        elif "code_snippets" in existing_tables:
            command.stamp(alembic_cfg, "0008")
        elif "test_runs" in existing_tables:
            command.stamp(alembic_cfg, "0007")
        elif "hosting_connections" in existing_tables:
            command.stamp(alembic_cfg, "0006")
        elif "database_connections" in existing_tables:
            command.stamp(alembic_cfg, "0005")
        elif "api_collections" in existing_tables:
            command.stamp(alembic_cfg, "0004")
        elif "repositories" in existing_tables:
            command.stamp(alembic_cfg, "0003")
        elif "projects" in existing_tables:
            command.stamp(alembic_cfg, "0002")
        else:
            command.stamp(alembic_cfg, "0001")

    command.upgrade(alembic_cfg, "head")


def init_database(database_url: Optional[str] = None) -> Engine:
    """Initialize SQLite schema via Alembic migrations (or create_all for :memory:)."""
    # Import models so metadata is populated.
    import src.models  # noqa: F401

    engine = configure_database(database_url)
    resolved_url = database_url or settings.database_url
    if resolved_url == "sqlite:///:memory:":
        Base.metadata.create_all(bind=engine)
    else:
        _run_alembic_migrations(engine, resolved_url)
    return engine


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session and closing it afterward."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> Dict[str, object]:
    """Verify database connectivity by executing a lightweight SELECT 1 probe."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "connected": True,
            "dialect": engine.dialect.name,
            "path": str(settings.resolved_db_path),
            "error": None,
        }
    except Exception as exc:  # pragma: no cover - defensive fallback
        return {
            "connected": False,
            "dialect": "sqlite",
            "path": str(settings.resolved_db_path),
            "error": str(exc),
        }
