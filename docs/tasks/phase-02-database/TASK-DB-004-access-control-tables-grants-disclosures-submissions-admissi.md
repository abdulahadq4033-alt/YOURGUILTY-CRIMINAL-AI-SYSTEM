# TASK-DB-004: Access-control tables: grants, disclosures, submissions, admission

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Authoritative ACL storage separate from admissibility.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md)

## Implementation Steps
1. Models for evidence_grants, disclosure_events, evidence_submissions, admissibility_decisions
2. Unique and FK constraints
3. Indexes for principal lookups

## Expected Files / Modules
backend/yourguilty/store/models/access.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Grant revocation possible with history
- [x] Admission status independent from grants

## Testing Requirements
Constraint tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented: Created authoritative ACL and procedural admission ORM models (`EvidenceGrantRow`, `DisclosureEventRow`, `EvidenceSubmissionRow`, `AdmissibilityDecisionRow`) in `backend/yourguilty/store/models/access.py`, Alembic migration `0004_access_control_tables.py` (with partial unique index `uq_evidence_grants_active` preserving revocation history), and tests in `backend/tests/test_db_access.py`.
Files changed:
- Added `backend/yourguilty/store/models/access.py`, `backend/alembic/versions/0004_access_control_tables.py`, `backend/tests/test_db_access.py`
- Updated `backend/yourguilty/store/models/__init__.py`
- Updated `docs/tasks/phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-DB-004` → `COMPLETED`, Phase 02 Completed → `4`)
Tests run:
- `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head` against live Compose Postgres → `0004_access_control_tables` applied, reverted, and re-applied cleanly.
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Contracts: 5 kept, 0 broken.`
- `uv --directory backend run --no-sync pytest -v` → `69 passed in 26.83s` (2 new ACL history/independence tests).
Acceptance criteria:
- [x] Grant revocation possible with history (revoked rows retain `revoked_at` while partial unique index permits subsequent re-grants).
- [x] Admission status independent from grants (`ADR-010` verified).
Deviations from spec:
- Kept `granted_by_event_id`, `trial_event_id`, and `ruling_id` as nullable string IDs rather than hard FKs to `trial_events`/`rulings` so pre-trial grants work before trial start and migration `0004` runs independently before `0005`.
Open issues / follow-ups:
- None. Proceeding to `TASK-DB-005`.
