# TASK-DB-001: SQLAlchemy base, sessions and Alembic migrations

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Database access layer with migrations.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-FND-006](../phase-01-foundation/TASK-FND-006-docker-compose-for-postgres-and-qdrant.md), [TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Configure engine/session factories for app and truth roles separately
2. Initialize Alembic
3. Create first migration with extensions/schemas

## Expected Files / Modules
backend/yourguilty/store/db.py, alembic/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Migration up/down works on empty DB
- [x] Two separate engines (app, truth) never share credentials

## Testing Requirements
Migration test in CI against Compose Postgres. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented: Created separate `AppBase` (`public`) and `TruthBase` (`truth`) declarative bases, `create_app_engine`, `create_truth_engine`, `create_session_factory`, and `session_scope` in `backend/yourguilty/store/db.py`; initialized Alembic (`backend/alembic.ini`, `backend/alembic/env.py`, `0001_baseline.py`); moved `CREATE EXTENSION IF NOT EXISTS pgcrypto;` into `infra/postgres/init.sql` so least-privilege `app` role runs Alembic cleanly; added `backend/tests/test_db_foundation.py`.
Files changed:
- Added `backend/yourguilty/store/db.py`, `backend/yourguilty/store/models/__init__.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_baseline.py`, `backend/tests/test_db_foundation.py`
- Updated `backend/pyproject.toml` and `backend/uv.lock` (`sqlalchemy==2.1.10`, `psycopg==3.3.10`, `alembic==1.20.1`)
- Updated `infra/postgres/init.sql` (added `CREATE EXTENSION IF NOT EXISTS pgcrypto;`)
- Updated `docs/tasks/phase-02-database/TASK-DB-001-sqlalchemy-base-sessions-and-alembic-migrations.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-DB-001` → `COMPLETED`, Phase 02 Completed → `1`)
Tests run:
- `alembic upgrade head`, `alembic downgrade base`, `alembic upgrade head` against live Compose Postgres (`app` role on `127.0.0.1:5434`) → exit 0, `0001_baseline` applied, reverted, and re-applied cleanly.
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Contracts: 5 kept, 0 broken.`
- `uv --directory backend run --no-sync pytest -v` → `56 passed in 22.65s`.
Acceptance criteria:
- [x] Migration up/down works on empty DB (verified live on Compose Postgres).
- [x] Two separate engines (`app`, `truth`) never share credentials (`test_app_and_truth_engines_never_share_credentials`).
Deviations from spec:
- Installed `pgcrypto` in `infra/postgres/init.sql` (superuser init) because least-privilege `app` role intentionally lacks database-level `CREATE` extension privilege.
Open issues / follow-ups:
- None. Proceeding to `TASK-DB-002`.
