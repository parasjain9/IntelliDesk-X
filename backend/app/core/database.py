from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

# Default PostgreSQL connection pool settings.
POOL_SIZE = 5
MAX_OVERFLOW = 10
POOL_TIMEOUT_SECONDS = 30
POOL_RECYCLE_SECONDS = 1800


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.x ORM models."""


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with pooling appropriate for the backend.

    Note: create_engine() is lazy and does not connect to PostgreSQL until
    a query or connection is explicitly requested.
    """
    engine_kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
    }

    if database_url.startswith("sqlite"):
        # SQLite does not support QueuePool arguments like pool_size/max_overflow.
        engine_kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            engine_kwargs["poolclass"] = StaticPool
    else:
        # Standard production-oriented PostgreSQL connection pooling.
        engine_kwargs.update(
            {
                "pool_size": POOL_SIZE,
                "max_overflow": MAX_OVERFLOW,
                "pool_timeout": POOL_TIMEOUT_SECONDS,
                "pool_recycle": POOL_RECYCLE_SECONDS,
            }
        )

    return create_engine(database_url, **engine_kwargs)


def create_session_factory(bind_engine: Engine) -> sessionmaker[Session]:
    """Create a configured SQLAlchemy session factory bound to an engine."""
    return sessionmaker(
        bind=bind_engine,
        class_=Session,
        autocommit=False,
        autoflush=False,
    )


settings = get_settings()
engine = create_db_engine(settings.database_url)
SessionLocal = create_session_factory(engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
