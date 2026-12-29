"""SQLAlchemy engine and session management (SQLite by default, PostgreSQL-compatible)."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Dict, Iterator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config.settings import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


_ENGINES: Dict[str, Engine] = {}
_SESSION_FACTORIES: Dict[str, sessionmaker] = {}


def get_engine(database_url: Optional[str] = None) -> Engine:
    """Create or return a cached SQLAlchemy engine for the given URL."""
    url = database_url or get_settings().database_url
    if url not in _ENGINES:
        connect_args = {}
        if url.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
        engine = create_engine(url, connect_args=connect_args, future=True)

        if url.startswith("sqlite"):
            @event.listens_for(engine, "connect")
            def _set_sqlite_pragma(dbapi_connection, _connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        _ENGINES[url] = engine
        _SESSION_FACTORIES[url] = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _ENGINES[url]


def init_db(database_url: Optional[str] = None) -> Engine:
    """Create all database tables if they do not yet exist."""
    import database.models  # noqa: F401  # ensure models are registered

    engine = get_engine(database_url)
    Base.metadata.create_all(bind=engine)
    return engine


@contextmanager
def get_session(database_url: Optional[str] = None) -> Iterator[Session]:
    """Provide a transactional SQLAlchemy session scope."""
    url = database_url or get_settings().database_url
    if url not in _SESSION_FACTORIES:
        init_db(url)
    factory = _SESSION_FACTORIES[url]
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
