"""SQLite database engine, session management, and initialization helpers."""

from pathlib import Path
from typing import Dict, Generator, Optional

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config import settings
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


def init_database(database_url: Optional[str] = None) -> Engine:
    """Create all registered SQLAlchemy tables in the SQLite database."""
    # Import models so metadata is populated before create_all.
    import src.models  # noqa: F401

    engine = configure_database(database_url)
    Base.metadata.create_all(bind=engine)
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
