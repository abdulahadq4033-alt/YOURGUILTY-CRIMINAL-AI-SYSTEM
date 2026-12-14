"""Configuration tests for Docker Compose and PostgreSQL role isolation."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_docker_compose_defines_postgres_and_qdrant_with_healthchecks() -> None:
    """docker-compose.yml must define postgres and qdrant services with healthchecks."""
    compose_file = REPO_ROOT / "docker-compose.yml"
    assert compose_file.exists(), "Expected root docker-compose.yml to exist"
    content = compose_file.read_text(encoding="utf-8")

    assert "postgres:" in content
    assert "qdrant:" in content
    assert "healthcheck:" in content
    assert "pg_isready" in content
    assert "/dev/tcp/127.0.0.1/6333" in content
    assert "infra/postgres/init.sql" in content


def test_postgres_init_sql_creates_roles_and_isolates_truth_schema() -> None:
    """init.sql must create app/truth_rw/readonly_eval roles and block app from truth."""
    init_sql = REPO_ROOT / "infra" / "postgres" / "init.sql"
    assert init_sql.exists(), "Expected infra/postgres/init.sql to exist"
    sql = init_sql.read_text(encoding="utf-8")

    assert "CREATE ROLE app" in sql
    assert "CREATE ROLE truth_rw" in sql
    assert "CREATE ROLE readonly_eval" in sql
    assert "CREATE SCHEMA IF NOT EXISTS truth AUTHORIZATION truth_rw" in sql
    assert "REVOKE ALL ON SCHEMA truth FROM app" in sql
    assert "REVOKE ALL ON TABLES FROM app" in sql
