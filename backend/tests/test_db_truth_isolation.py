"""Hidden-truth schema isolation, role separation, and privilege tests (INV-03)."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from yourguilty.core.config import AppSettings
from yourguilty.store.db import AppBase, TruthBase, normalize_psycopg_url
from yourguilty.store.models import truth as _truth_models  # noqa: F401

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "yourguilty"

# Modules allowed to mention truth connection settings: the definition module, the
# log redactor, the Truth Engine itself, the evaluation harness, and admin API.
_TRUTH_SETTING_ALLOWED_PATHS = (
    "core/config.py",
    "core/logging.py",
    "truth/",
    "evaluation/",
    "api/admin/",
)

_TRUTH_SETTING_MARKERS = (
    "TRUTH_DATABASE_URL",
    "truth_database_url",
    "TruthSettings",
    "get_truth_settings",
    "create_truth_engine",
)

_TRUTH_TABLES = (
    "truth.truth_packages",
    "truth.true_events",
    "truth.belief_records",
    "truth.evidence_origins",
    "truth.planted_contradictions",
    "truth.publication_log",
)


def _is_allowed_truth_setting_module(relative_path: str) -> bool:
    """Return whether a package module may reference truth connection settings."""
    return any(
        relative_path == allowed or relative_path.startswith(allowed)
        for allowed in _TRUTH_SETTING_ALLOWED_PATHS
    )


def test_truth_tables_are_completely_disjoint_from_app_metadata() -> None:
    """AppBase.metadata must never contain truth.* tables."""
    assert not any(table.schema == "truth" for table in AppBase.metadata.tables.values())
    expected_truth_tables = {
        "truth.truth_packages",
        "truth.true_events",
        "truth.belief_records",
        "truth.evidence_origins",
        "truth.planted_contradictions",
        "truth.publication_log",
    }
    assert expected_truth_tables.issubset(set(TruthBase.metadata.tables.keys()))


def test_truth_connection_settings_are_confined_to_truth_and_eval_modules() -> None:
    """No agent-facing module may reference truth credentials or engine construction."""
    violations: list[str] = []
    for source_file in PACKAGE_ROOT.rglob("*.py"):
        relative_path = source_file.relative_to(PACKAGE_ROOT).as_posix()
        contents = source_file.read_text(encoding="utf-8")
        if any(marker in contents for marker in _TRUTH_SETTING_MARKERS):
            if not _is_allowed_truth_setting_module(relative_path):
                violations.append(relative_path)

    assert violations == [], (
        "Truth connection settings leaked outside truth/evaluation modules: "
        f"{sorted(violations)}"
    )

    store_db = (PACKAGE_ROOT / "store" / "db.py").read_text(encoding="utf-8")
    assert "create_truth_engine" not in store_db
    assert "get_truth_settings" not in store_db


def test_app_settings_never_expose_truth_connection_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    """AppSettings ignores TRUTH_DATABASE_URL even when the process has it set."""
    monkeypatch.setenv(
        "TRUTH_DATABASE_URL",
        "postgresql://truth_rw:should_not_leak@127.0.0.1:5434/yourguilty",
    )
    settings = AppSettings(
        _env_file=None,
        database_url="postgresql://app:app_pw@127.0.0.1:5434/yourguilty",  # type: ignore[arg-type]
        qdrant_url="http://127.0.0.1:6333",
    )

    assert "truth_database_url" not in AppSettings.model_fields
    assert "truth_database_url" not in settings.model_dump()
    summary = settings.safe_summary()
    assert all("truth" not in key for key in summary)
    assert "should_not_leak" not in str(summary)


@pytest.mark.skipif(
    not os.environ.get("RUN_POSTGRES_PRIVILEGE_TESTS"),
    reason="Set RUN_POSTGRES_PRIVILEGE_TESTS=1 to run live Postgres role privilege tests",
)
def test_live_postgres_app_role_cannot_select_from_truth_tables() -> None:
    """Live Postgres: app role must be denied SELECT on every truth.* table."""
    app_url = normalize_psycopg_url(os.environ["DATABASE_URL"])
    truth_url = normalize_psycopg_url(os.environ["TRUTH_DATABASE_URL"])

    app_engine = create_engine(app_url)
    truth_engine = create_engine(truth_url)
    try:
        with truth_engine.connect() as conn:
            count = conn.execute(text("SELECT count(*) FROM truth.truth_packages")).scalar_one()
            assert count >= 0

        for table_name in _TRUTH_TABLES:
            with pytest.raises(ProgrammingError):
                with app_engine.connect() as conn:
                    conn.execute(text(f"SELECT 1 FROM {table_name} LIMIT 1"))
    finally:
        app_engine.dispose()
        truth_engine.dispose()


@pytest.mark.skipif(
    not os.environ.get("RUN_POSTGRES_PRIVILEGE_TESTS"),
    reason="Set RUN_POSTGRES_PRIVILEGE_TESTS=1 to run live Postgres role privilege tests",
)
def test_live_postgres_app_role_has_no_truth_schema_privileges() -> None:
    """Live Postgres: app has no USAGE, CREATE, or table privileges on schema truth."""
    truth_engine = create_engine(normalize_psycopg_url(os.environ["TRUTH_DATABASE_URL"]))
    try:
        with truth_engine.connect() as conn:
            privileges = conn.execute(
                text(
                    """
                    SELECT has_schema_privilege('app', 'truth', 'USAGE'),
                           has_schema_privilege('app', 'truth', 'CREATE'),
                           has_table_privilege('app', 'truth.truth_packages', 'SELECT'),
                           has_table_privilege('app', 'truth.true_events', 'INSERT'),
                           has_table_privilege('app', 'truth.belief_records', 'UPDATE'),
                           has_table_privilege('app', 'truth.evidence_origins', 'DELETE')
                    """
                )
            ).one()
            assert tuple(privileges) == (False, False, False, False, False, False)
    finally:
        truth_engine.dispose()


@pytest.mark.skipif(
    not os.environ.get("RUN_POSTGRES_PRIVILEGE_TESTS"),
    reason="Set RUN_POSTGRES_PRIVILEGE_TESTS=1 to run live Postgres role privilege tests",
)
def test_live_postgres_truth_rw_can_write_truth_tables_with_rollback() -> None:
    """Live Postgres: truth_rw owns the truth schema and can SELECT/INSERT/UPDATE/DELETE."""
    truth_engine = create_engine(normalize_psycopg_url(os.environ["TRUTH_DATABASE_URL"]))
    package_id = f"truth_pkg_{uuid.uuid4().hex}"
    case_id = f"case_{uuid.uuid4().hex}"
    try:
        with truth_engine.connect() as conn:
            privileges = conn.execute(
                text(
                    """
                    SELECT has_schema_privilege('truth_rw', 'truth', 'USAGE'),
                           has_schema_privilege('truth_rw', 'truth', 'CREATE'),
                           has_table_privilege('truth_rw', 'truth.truth_packages', 'SELECT'),
                           has_table_privilege('truth_rw', 'truth.truth_packages', 'INSERT'),
                           has_table_privilege('truth_rw', 'truth.truth_packages', 'UPDATE'),
                           has_table_privilege('truth_rw', 'truth.truth_packages', 'DELETE')
                    """
                )
            ).one()
            assert tuple(privileges) == (True, True, True, True, True, True)
            conn.rollback()

            transaction = conn.begin()
            try:
                conn.execute(
                    text(
                        """
                        INSERT INTO truth.truth_packages
                            (id, case_id, seed, generator_version,
                             culprit_character_id, verdict_truth, summary)
                        VALUES
                            (:id, :case_id, 42, 'test-1.0',
                             'char_test_culprit', 'guilty', 'Privilege probe only')
                        """
                    ),
                    {"id": package_id, "case_id": case_id},
                )
                row = conn.execute(
                    text(
                        "SELECT case_id, summary FROM truth.truth_packages WHERE id = :id"
                    ),
                    {"id": package_id},
                ).one()
                assert row[0] == case_id
                assert row[1] == "Privilege probe only"

                conn.execute(
                    text(
                        "UPDATE truth.truth_packages SET summary = :summary WHERE id = :id"
                    ),
                    {"summary": "Updated probe", "id": package_id},
                )
                conn.execute(
                    text("DELETE FROM truth.truth_packages WHERE id = :id"),
                    {"id": package_id},
                )
                remaining = conn.execute(
                    text("SELECT id FROM truth.truth_packages WHERE id = :id"),
                    {"id": package_id},
                ).first()
                assert remaining is None
            finally:
                transaction.rollback()
    finally:
        truth_engine.dispose()


@pytest.mark.skipif(
    not os.environ.get("RUN_POSTGRES_PRIVILEGE_TESTS"),
    reason="Set RUN_POSTGRES_PRIVILEGE_TESTS=1 to run live Postgres role privilege tests",
)
def test_live_postgres_readonly_eval_can_select_but_not_write_truth() -> None:
    """Live Postgres: readonly_eval may SELECT truth tables but never INSERT."""
    readonly_url = os.environ.get("READONLY_EVAL_DATABASE_URL")
    if not readonly_url:
        pytest.skip("Set READONLY_EVAL_DATABASE_URL to run the read-only role privilege test")

    readonly_engine = create_engine(normalize_psycopg_url(readonly_url))
    package_id = f"truth_pkg_{uuid.uuid4().hex}"
    case_id = f"case_{uuid.uuid4().hex}"
    try:
        with readonly_engine.connect() as conn:
            count = conn.execute(text("SELECT count(*) FROM truth.truth_packages")).scalar_one()
            assert count >= 0

            privileges = conn.execute(
                text(
                    """
                    SELECT has_schema_privilege('readonly_eval', 'truth', 'USAGE'),
                           has_schema_privilege('readonly_eval', 'truth', 'CREATE'),
                           has_table_privilege('readonly_eval', 'truth.truth_packages', 'SELECT'),
                           has_table_privilege('readonly_eval', 'truth.truth_packages', 'INSERT'),
                           has_table_privilege('readonly_eval', 'truth.truth_packages', 'UPDATE'),
                           has_table_privilege('readonly_eval', 'truth.truth_packages', 'DELETE')
                    """
                )
            ).one()
            assert tuple(privileges) == (True, False, True, False, False, False)

        with pytest.raises(ProgrammingError):
            with readonly_engine.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO truth.truth_packages
                            (id, case_id, seed, generator_version,
                             culprit_character_id, verdict_truth, summary)
                        VALUES
                            (:id, :case_id, 42, 'test-1.0',
                             'char_test_culprit', 'guilty', 'Must be denied')
                        """
                    ),
                    {"id": package_id, "case_id": case_id},
                )
    finally:
        readonly_engine.dispose()
