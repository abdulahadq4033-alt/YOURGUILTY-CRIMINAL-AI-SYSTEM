"""Engine construction for the isolated Hidden Truth store (Truth Engine/evaluation only).

This module is the only runtime entry point allowed to read ``TRUTH_DATABASE_URL``.
It lives inside the protected ``yourguilty.truth`` package so the agent runtime
cannot import it without tripping the import-linter contract (INV-03).
"""

from __future__ import annotations

from sqlalchemy import Engine, create_engine

from yourguilty.core.config import TruthSettings, get_truth_settings
from yourguilty.store.db import normalize_psycopg_url


def create_truth_engine(
    settings: TruthSettings | None = None,
    *,
    echo: bool = False,
) -> Engine:
    """Create a SQLAlchemy engine bound strictly to the isolated truth_rw credentials."""
    resolved = settings if settings is not None else get_truth_settings()
    url = normalize_psycopg_url(resolved.truth_database_url.get_secret_value())
    return create_engine(url, echo=echo, pool_pre_ping=True)
