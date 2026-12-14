# TASK-DB-002: Core tables: users, cases, characters, agents

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: SMALL

## Objective
Create tables and ORM models for cases and principals.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-001](../phase-02-database/TASK-DB-001-sqlalchemy-base-sessions-and-alembic-migrations.md)

## Implementation Steps
1. Define models per DATA_MODEL.md
2. Add migration
3. Add repositories (non-evidence)

## Expected Files / Modules
backend/yourguilty/store/models/core.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Tables exist with constraints
- [x] case_characters.public_profile has no secret fields by schema validation

## Testing Requirements
Model CRUD tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented: Created core ORM models (`UserRow`, `CaseRow`, `CaseCharacterRow`, `AgentRow`) with `PublicCharacterProfile` strict schema validation (`extra="forbid"`), `CoreRepository`, Alembic migration `0002_core_tables.py`, and CRUD/constraint tests (`backend/tests/test_db_core.py`).
Files changed:
- Added `backend/yourguilty/store/models/core.py`, `backend/yourguilty/store/repositories/__init__.py`, `backend/yourguilty/store/repositories/core.py`, `backend/alembic/versions/0002_core_tables.py`, `backend/tests/test_db_core.py`
- Updated `backend/yourguilty/store/models/__init__.py`, `backend/alembic/env.py`
- Updated `docs/tasks/phase-02-database/TASK-DB-002-core-tables-users-cases-characters-agents.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-DB-002` → `COMPLETED`, Phase 02 Completed → `2`)
Tests run:
- `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head` against live Compose Postgres → `0002_core_tables` applied, reverted, and re-applied cleanly.
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Contracts: 5 kept, 0 broken.`
- `uv --directory backend run --no-sync pytest -v` → `64 passed in 22.95s` (8 new core DB/schema validation tests).
Acceptance criteria:
- [x] Tables exist with constraints (live Postgres migration + unique/FK constraint tests).
- [x] `case_characters.public_profile` has no secret fields by schema validation (`PublicCharacterProfile` + `@validates("public_profile")`).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceeding to `TASK-DB-003`.
