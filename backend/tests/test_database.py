from collections.abc import Generator
from unittest.mock import patch

import pytest
from sqlalchemy import Engine, Integer, MetaData, String, inspect, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core.database import (
    Base,
    create_db_engine,
    create_session_factory,
    get_db,
)


class _TestBase(DeclarativeBase):
    """Isolated declarative base so test tables never pollute app metadata."""


class _SampleRecord(_TestBase):
    """Test-only ORM model kept strictly inside this test file."""

    __tablename__ = "sample_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


@pytest.fixture
def sqlite_engine() -> Generator[Engine, None, None]:
    """Provide an isolated SQLite in-memory engine for each test."""
    test_engine = create_db_engine("sqlite:///:memory:")
    try:
        yield test_engine
    finally:
        test_engine.dispose()


def test_declarative_base_metadata() -> None:
    assert issubclass(Base, DeclarativeBase)
    assert isinstance(Base.metadata, MetaData)


def test_engine_creation(sqlite_engine: Engine) -> None:
    assert isinstance(sqlite_engine, Engine)
    assert sqlite_engine.dialect.name == "sqlite"


def test_session_factory_creates_session(sqlite_engine: Engine) -> None:
    session_factory = create_session_factory(sqlite_engine)
    session = session_factory()
    try:
        assert isinstance(session, Session)
        assert session.is_active
        assert session.get_bind() is sqlite_engine
    finally:
        session.close()


def test_get_db_creates_and_closes_session_on_success(sqlite_engine: Engine) -> None:
    test_session_factory = create_session_factory(sqlite_engine)
    close_calls = 0

    def tracked_session_factory() -> Session:
        nonlocal close_calls
        session = test_session_factory()
        original_close = session.close

        def wrapped_close() -> None:
            nonlocal close_calls
            close_calls += 1
            original_close()

        session.close = wrapped_close  # type: ignore[method-assign]
        return session

    with patch("app.core.database.SessionLocal", side_effect=tracked_session_factory):
        db_generator = get_db()
        session = next(db_generator)
        assert isinstance(session, Session)
        assert close_calls == 0

        # Advancing the generator runs the finally block and closes the session.
        with pytest.raises(StopIteration):
            next(db_generator)

        assert close_calls == 1


def test_get_db_closes_session_on_exception(sqlite_engine: Engine) -> None:
    test_session_factory = create_session_factory(sqlite_engine)
    close_calls = 0

    def tracked_session_factory() -> Session:
        nonlocal close_calls
        session = test_session_factory()
        original_close = session.close

        def wrapped_close() -> None:
            nonlocal close_calls
            close_calls += 1
            original_close()

        session.close = wrapped_close  # type: ignore[method-assign]
        return session

    with patch("app.core.database.SessionLocal", side_effect=tracked_session_factory):
        db_generator = get_db()
        _ = next(db_generator)

        with pytest.raises(RuntimeError, match="simulated failure"):
            db_generator.throw(RuntimeError("simulated failure"))

        assert close_calls == 1


def test_table_creation(sqlite_engine: Engine) -> None:
    _TestBase.metadata.create_all(bind=sqlite_engine)
    table_names = inspect(sqlite_engine).get_table_names()
    assert "sample_records" in table_names


def test_insert_and_retrieve_records(sqlite_engine: Engine) -> None:
    _TestBase.metadata.create_all(bind=sqlite_engine)
    session_factory = create_session_factory(sqlite_engine)

    with session_factory() as write_session:
        record = _SampleRecord(name="connectivity-check")
        write_session.add(record)
        write_session.commit()
        created_id = record.id

    with session_factory() as read_session:
        retrieved = read_session.execute(
            select(_SampleRecord).where(_SampleRecord.id == created_id)
        ).scalar_one_or_none()

    assert retrieved is not None
    assert retrieved.id == created_id
    assert retrieved.name == "connectivity-check"
