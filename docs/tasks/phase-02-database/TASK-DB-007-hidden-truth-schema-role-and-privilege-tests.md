# TASK-DB-007: Hidden-truth schema, role and privilege tests

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Physically isolate truth tables.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-001](../phase-02-database/TASK-DB-001-sqlalchemy-base-sessions-and-alembic-migrations.md)

## Implementation Steps
1. Create truth schema tables (truth_packages, true_events, belief_records, evidence_origins, planted_contradictions, publication_log)
2. Grant only truth_rw
3. Test app role denied

## Expected Files / Modules
backend/yourguilty/store/models/truth.py, infra/postgres/init.sql
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] App-role SELECT on truth.* fails
- [x] Connection settings for truth only exist in truth/eval modules

## Testing Requirements
Privilege tests (INV-03). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented and verified physical Hidden Truth isolation.

What was implemented:
- Truth tables already existed in `backend/yourguilty/store/models/truth.py` and `backend/alembic/versions_truth/0001_truth_tables.py`; the truth migration was applied to the live Postgres database and verified in `truth.alembic_version`.
- Least-privilege role grants in `infra/postgres/init.sql`: `app` has no `truth` schema privileges, `truth_rw` owns the schema, `readonly_eval` has `USAGE` + `SELECT` only.
- Moved truth engine construction from `yourguilty/store/db.py` to `yourguilty/truth/db.py` so truth credentials are only reachable through the protected `yourguilty.truth` package (import-linter enforced).
- Added `backend/alembic_truth.ini` so truth migrations run against their own version table (`truth.alembic_version`) instead of mixing with app revisions.
- Added `READONLY_EVAL_DATABASE_URL` to `.env.example`.

Tests: `backend/tests/test_db_truth_isolation.py` now covers metadata disjointness, a source scan proving truth connection settings appear only in `core/config.py`, `core/logging.py`, `truth/`, `evaluation/`, and `api/admin/`, an `AppSettings` leakage test, live `app` SELECT denial on every truth table, live schema/table privilege catalogs (app false, truth_rw full DML+DDL, readonly_eval SELECT-only), a live truth_rw insert/update/delete transaction rolled back for cleanliness, and a live readonly_eval insert denial.

Results: 7 passed with `RUN_POSTGRES_PRIVILEGE_TESTS=1` and live URLs; full backend suite 79 passed, 4 skipped; ruff clean.

Deviations: `-x scope=truth` could not switch Alembic version locations, so a separate `alembic_truth.ini` is used. Open issues: none.
