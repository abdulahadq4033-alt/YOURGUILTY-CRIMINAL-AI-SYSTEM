---
name: Database Migration Conventions
description: Use when changing SQLAlchemy models, Alembic migrations, repositories, database roles/permissions, or inspecting the local YOURGUILTY PostgreSQL database.
---

# Database Migration Conventions

Read `docs/DATA_MODEL.md`, `docs/MASTER_ARCHITECTURE.md`, the task file, and existing migrations/models before editing.

## Schema and migration rules
- PostgreSQL main DB, SQLAlchemy + Alembic. App migrations live in `backend/alembic/versions/`; Hidden Truth migrations live separately in `backend/alembic/versions_truth/` and use the protected truth configuration (`alembic_truth.ini`). Never combine truth tables into public/app migrations.
- Never rewrite, squash, rename, or delete existing migration history; add a new forward migration with the next sequence prefix. Provide a safe downgrade where supported and test upgrade/downgrade behavior with disposable local test databases.
- Follow `docs/DATA_MODEL.md` naming/types (typed prefixed string IDs like `case_`, `ev_`, `doc_`, `chk_`, `clm_`, `evt_`; timestamps; JSONB columns; unique constraints/indexes) unless the task explicitly defines a schema change. Update `docs/DATA_MODEL.md` and task docs when schema changes.
- Preserve append-only and immutability semantics (`evidence_versions`, `trial_events`, provenance), label inheritance, and least-privilege grants. Changing an `APPROVED` decision is forbidden; log genuine problems under Open issues in `ARCHITECTURAL_DECISIONS.md` and ask.
- Respect the DB-009 boundary: direct ORM/raw SQL access to protected tables stays in allowed `store/repositories/` modules; repositories/service helpers flush but do not commit when the surrounding session/request owns transaction and savepoint semantics. Use SAVEPOINTs for operations that must roll back partially (for example rejected uploads) and wrap database/driver errors in domain errors with clean rollback.
- Never access EMR or unrelated databases; never reuse their credentials. Use only dedicated local YOURGUILTY PostgreSQL containers/roles.

## Roles, secrets, and inspection
- Roles are separated: application runtime role, `truth_rw` confined to the protected truth package, and `readonly_eval` for read-only inspection/evaluation. Never give runtime or MCP inspection credentials for `truth_rw` or a privileged superuser.
- Inspect with read-only methods/Alembic metadata and the read-only role only. Never run destructive commands (`DROP`, `TRUNCATE`, `DELETE`, reset/clean, `ALTER` outside an intentional migration run). Never print passwords or secret connection URLs.
- Live PostgreSQL privilege tests run only when required by the task, only against dedicated local test databases, with documented flags/env vars (`RUN_POSTGRES_PRIVILEGE_TESTS=1` plus dedicated local test URLs configured in the test environment); never point them at production/EMR databases or commit URLs. Report skipped live tests honestly.
- The PostgreSQL Toolbox MCP uses `POSTGRES_HOST/PORT/DATABASE/USER/PASSWORD` env vars targeting `127.0.0.1:5434` database `yourguilty` role `readonly_eval`; keep it read-only and never feed it privileged credentials.

## Verification (from `backend`)
- Targeted migration/repository/privilege tests, then full `.\.venv\Scripts\python.exe -m pytest -q`
- `.\.venv\Scripts\ruff.exe check .`
- `.\.venv\Scripts\lint-imports.exe` — keep boundary contracts green.
