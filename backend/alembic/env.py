"""Alembic migration environment supporting separate app (`public`) and `truth` scopes."""

from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from yourguilty.core.config import get_settings, get_truth_settings
from yourguilty.store import models as _models  # noqa: F401
from yourguilty.store.db import AppBase, TruthBase, normalize_psycopg_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _resolve_scope() -> str:
    """Resolve migration scope from -x scope=... or ALEMBIC_SCOPE (app by default)."""
    x_args = context.get_x_argument(as_dictionary=True)
    return x_args.get("scope") or os.environ.get("ALEMBIC_SCOPE", "app")


def _resolve_url(scope: str) -> str:
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return normalize_psycopg_url(configured)
    if scope == "truth":
        return normalize_psycopg_url(get_truth_settings().truth_database_url.get_secret_value())
    return normalize_psycopg_url(get_settings().database_url.get_secret_value())


def _target_metadata(scope: str):
    if scope == "truth":
        from yourguilty.store.models import truth as _truth_models  # noqa: F401

        config.set_main_option("version_locations", "alembic/versions_truth")
        return TruthBase.metadata
    return AppBase.metadata


def run_migrations_offline() -> None:
    """Run migrations in offline mode."""
    scope = _resolve_scope()
    url = _resolve_url(scope)
    context.configure(
        url=url,
        target_metadata=_target_metadata(scope),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=(scope == "truth"),
        version_table_schema="truth" if scope == "truth" else None,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode."""
    scope = _resolve_scope()
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _resolve_url(scope)

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=_target_metadata(scope),
            include_schemas=(scope == "truth"),
            version_table_schema="truth" if scope == "truth" else None,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
