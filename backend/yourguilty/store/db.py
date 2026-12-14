"""SQLAlchemy 2.0 declarative bases, engines, and session factories for the app role.

Hidden Truth engine construction lives in ``yourguilty.truth.db`` so that the
agent runtime never has an import path to truth credentials (INV-03).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from yourguilty.core.config import AppSettings, get_settings


class AppBase(DeclarativeBase):
    """Declarative base for application tables in the default `public` schema."""


class TruthBase(DeclarativeBase):
    """Declarative base for Hidden Truth tables isolated in the `truth` schema."""

    metadata = MetaData(schema="truth")


def normalize_psycopg_url(raw_url: str) -> str:
    """Normalize postgresql:// URLs to use the psycopg v3 SQLAlchemy dialect."""
    cleaned = raw_url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return cleaned
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    return cleaned


def create_app_engine(
    settings: AppSettings | None = None,
    *,
    echo: bool = False,
) -> Engine:
    """Create a SQLAlchemy engine bound strictly to the application role credentials."""
    resolved = settings if settings is not None else get_settings()
    url = normalize_psycopg_url(resolved.database_url.get_secret_value())
    return create_engine(url, echo=echo, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Build a SQLAlchemy sessionmaker factory for a given engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Provide a transactional Session scope with automatic commit/rollback."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
