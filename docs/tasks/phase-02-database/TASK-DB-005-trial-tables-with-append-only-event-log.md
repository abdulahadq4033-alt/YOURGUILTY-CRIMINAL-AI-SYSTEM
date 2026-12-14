# TASK-DB-005: Trial tables with append-only event log

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
trials, phases, turns, trial_events (monotonic seq, idempotency key), agent_actions, validation_records, objections, rulings.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-002](../phase-02-database/TASK-DB-002-core-tables-users-cases-characters-agents.md)

## Implementation Steps
1. Models and migration
2. DB trigger or permission denying UPDATE/DELETE on trial_events
3. Unique (trial_id, seq) and idempotency_key

## Expected Files / Modules
backend/yourguilty/store/models/trial.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] UPDATE/DELETE on trial_events fails for the app role
- [x] Duplicate idempotency key rejected

## Testing Requirements
Tests for append-only and idempotency. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented: Created trial ORM models (`TrialRow`, `TrialPhaseRow`, `TrialTurnRow`, `TrialEventRow`, `AgentActionRow`, `ValidationRecordRow`, `ObjectionRow`, `RulingRow`) in `backend/yourguilty/store/models/trial.py`, Alembic migration `0005_trial_tables.py` (with PostgreSQL `BEFORE UPDATE OR DELETE` trigger `trg_trial_events_append_only`), and tests in `backend/tests/test_db_trial.py`.
Files changed:
- Added `backend/yourguilty/store/models/trial.py`, `backend/alembic/versions/0005_trial_tables.py`, `backend/tests/test_db_trial.py`
- Updated `backend/yourguilty/store/models/__init__.py`
- Updated `docs/tasks/phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-DB-005` → `COMPLETED`, Phase 02 Completed → `5`)
Tests run:
- `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head` against live Compose Postgres → `0005_trial_tables` applied, reverted, and re-applied cleanly.
- Live Postgres trigger test (`psql -U app` `UPDATE`/`DELETE` on `trial_events`) → `ERROR: trial_events is append-only; UPDATE and DELETE are forbidden` (probe rows cleaned up afterwards).
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Contracts: 5 kept, 0 broken.`
- `uv --directory backend run --no-sync pytest -v` → `72 passed in 19.99s` (3 new append-only/idempotency/FK tests).
Acceptance criteria:
- [x] `UPDATE`/`DELETE` on `trial_events` fails for the `app` role (verified live on Compose Postgres and via ORM tests).
- [x] Duplicate idempotency key rejected (`uq_trial_events_idempotency_key` verified).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceeding to `TASK-DB-007`.
