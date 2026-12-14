"""Unit tests for SQLAlchemy engine separation, URL normalization, and session scopes."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from yourguilty.core.config import AppSettings, TruthSettings
from yourguilty.store.db import (
    AppBase,
    TruthBase,
    create_app_engine,
    create_session_factory,
    normalize_psycopg_url,
    session_scope,
)
from yourguilty.truth.db import create_truth_engine


def test_normalize_psycopg_url_converts_postgres_schemes() -> None:
    """postgresql:// and postgres:// URLs normalize to postgresql+psycopg://."""
    assert (
        normalize_psycopg_url("postgresql://app:pw@127.0.0.1:5434/yourguilty")
        == "postgresql+psycopg://app:pw@127.0.0.1:5434/yourguilty"
    )
    assert (
        normalize_psycopg_url("postgres://app:pw@127.0.0.1:5434/yourguilty")
        == "postgresql+psycopg://app:pw@127.0.0.1:5434/yourguilty"
    )
    assert (
        normalize_psycopg_url("postgresql+psycopg://app:pw@127.0.0.1:5434/yourguilty")
        == "postgresql+psycopg://app:pw@127.0.0.1:5434/yourguilty"
    )


def test_app_and_truth_engines_never_share_credentials() -> None:
    """App and Truth engines must use distinct roles, URLs, and MetaData schemas."""
    app_settings = AppSettings(
        _env_file=None,
        database_url="postgresql://app:app_pw@127.0.0.1:5434/yourguilty",  # type: ignore[arg-type]
        qdrant_url="http://127.0.0.1:6333",
    )
    truth_settings = TruthSettings(
        _env_file=None,
        truth_database_url="postgresql://truth_rw:truth_pw@127.0.0.1:5434/yourguilty",  # type: ignore[arg-type]
    )

    app_engine = create_app_engine(app_settings)
    truth_engine = create_truth_engine(truth_settings)
    try:
        assert app_engine is not truth_engine
        assert app_engine.url.username == "app"
        assert truth_engine.url.username == "truth_rw"
        assert app_engine.url.password != truth_engine.url.password
        assert AppBase.metadata is not TruthBase.metadata
        assert AppBase.metadata.schema is None
        assert TruthBase.metadata.schema == "truth"
    finally:
        app_engine.dispose()
        truth_engine.dispose()


def test_session_scope_commits_and_rolls_back_on_error() -> None:
    """session_scope commits normal transactions and rolls back on exceptions."""
    from sqlalchemy import create_engine

    engine = create_engine("sqlite+pysqlite:///:memory:")
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE items (name TEXT PRIMARY KEY)"))

        factory = create_session_factory(engine)
        with session_scope(factory) as session:
            session.execute(text("INSERT INTO items (name) VALUES ('ok')"))

        with pytest.raises(RuntimeError, match="boom"):
            with session_scope(factory) as session:
                session.execute(text("INSERT INTO items (name) VALUES ('rolled_back')"))
                raise RuntimeError("boom")

        with session_scope(factory) as session:
            rows = session.execute(text("SELECT name FROM items")).scalars().all()
        assert rows == ["ok"]
    finally:
        engine.dispose()
