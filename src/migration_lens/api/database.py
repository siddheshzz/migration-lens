"""
Database session and engine configuration.

Uses SQLite for tests (no Docker required) and PostgreSQL in production.
The DATABASE_URL environment variable controls which is used.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker



def normalize_database_url(url: str) -> str:
    """Use the psycopg (v3) driver for any PostgreSQL URL.

    ``postgres://`` and ``postgresql://`` otherwise pick a default driver that
    depends on the SQLAlchemy version (psycopg2 on 2.0, psycopg on 2.1).
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


_DATABASE_URL = normalize_database_url(
    os.environ.get("DATABASE_URL", "sqlite:///./migration_lens.db")
)

# connect_args only needed for SQLite (check_same_thread=False)
_connect_args = {"check_same_thread": False} if _DATABASE_URL.startswith("sqlite") else {}

_engine = create_engine(_DATABASE_URL, connect_args=_connect_args)
_SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


def get_db() -> Session:  # type: ignore[return]
    """FastAPI dependency — yields a database session and closes it after the request."""
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    """Create all tables defined in the ORM models. Called on startup."""
    from migration_lens.api.models import Base

    Base.metadata.create_all(bind=_engine)
