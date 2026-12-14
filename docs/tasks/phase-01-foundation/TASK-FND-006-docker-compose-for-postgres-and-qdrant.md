# TASK-FND-006: Docker Compose for Postgres and Qdrant

Status: COMPLETED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
Local services via Compose with separate DB roles prepared.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-002](../phase-01-foundation/TASK-FND-002-configuration-and-secrets-management.md)

## Implementation Steps
1. Write compose file (postgres, qdrant)
2. Init script creates roles app and truth_rw and schema truth
3. Document startup in README

## Expected Files / Modules
docker-compose.yml, infra/postgres/init.sql
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] `docker compose up` yields healthy services
- [x] app role cannot access schema truth

## Testing Requirements
SQL privilege test in DB-007. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Created `docker-compose.yml` (`postgres:16-alpine` + `qdrant/qdrant:v1.20.3` with healthchecks and named volumes), `infra/postgres/init.sql` (least-privilege roles `app`, `truth_rw`, `readonly_eval` + isolated schema `truth`), `README.md` startup instructions, and config tests in `backend/tests/test_infra_config.py`.
Files changed:
- Added `docker-compose.yml`, `infra/postgres/init.sql`, `backend/tests/test_infra_config.py`
- Updated `README.md` (added `## Local Infrastructure` section)
- Updated `docs/tasks/phase-01-foundation/TASK-FND-006-docker-compose-for-postgres-and-qdrant.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-006` → `COMPLETED`, Phase 01 Completed → `6`)
Tests run:
- `docker compose up -d --wait` & `docker compose ps` → `yourguilty-postgres` (`Up (healthy)`, `127.0.0.1:5434->5432/tcp`) and `yourguilty-qdrant` (`Up (healthy)`, `127.0.0.1:6333-6334->6333-6334/tcp`).
- Live Postgres privilege verification (`psql -U truth_rw` creates/inserts/drops `truth._probe`; `psql -U app` `SELECT * FROM truth._probe;` → `ERROR: permission denied for schema truth`).
- Live Qdrant readiness probe (`Invoke-RestMethod http://127.0.0.1:6333/readyz` → `all shards are ready`).
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Contracts: 5 kept, 0 broken.`
- `uv --directory backend run --no-sync pytest -v` → `53 passed in 18.25s`.
Acceptance criteria:
- [x] `docker compose up` yields healthy services (`yourguilty-postgres` and `yourguilty-qdrant` both healthy).
- [x] `app` role cannot access schema `truth` (live `psql` test returned `permission denied for schema truth`).
Deviations from spec:
- Defaulted Postgres host port in `docker-compose.yml` to `${POSTGRES_PORT:-5434}:5432` because `emr-postgres` was already bound to `127.0.0.1:5432` on the host.
Open issues / follow-ups:
- Phase 01 complete (6/7 `COMPLETED`, `TASK-FND-005` `IN_REVIEW` pending live GitHub PR run). Proceeding to Phase 02 (`TASK-DB-001`).
