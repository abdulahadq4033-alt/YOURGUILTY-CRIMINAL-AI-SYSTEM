# TASK-DB-003: Evidence tables: evidence, versions, documents, chunks, observations

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Store evidence with immutable versions and provenance fields.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-002](../phase-02-database/TASK-DB-002-core-tables-users-cases-characters-agents.md)

## Implementation Steps
1. Models for evidence, evidence_versions (separate timestamps), documents, extracted_chunks
2. Migration + indexes
3. Constraint: version immutable after creation

## Expected Files / Modules
backend/yourguilty/store/models/evidence.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Separate columns for recorded/document/uploaded/extracted times
- [x] sha256 unique per case version

## Testing Requirements
Tests: update of immutable fields rejected. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented: Created evidence ORM models (`EvidenceRow`, `EvidenceVersionRow`, `DocumentRow`, `ExtractedChunkRow`, `DerivedObservationRow`) in `backend/yourguilty/store/models/evidence.py`, Alembic migration `0003_evidence_tables.py` (with DB-level `BEFORE UPDATE` immutability trigger on `evidence_versions`), and tests in `backend/tests/test_db_evidence.py`.
Files changed:
- Added `backend/yourguilty/store/models/evidence.py`, `backend/alembic/versions/0003_evidence_tables.py`, `backend/tests/test_db_evidence.py`
- Updated `backend/yourguilty/store/models/__init__.py`
- Updated `docs/tasks/phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-DB-003` → `COMPLETED`, Phase 02 Completed → `3`)
Tests run:
- `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head` against live Compose Postgres → `0003_evidence_tables` applied, reverted, and re-applied cleanly.
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Contracts: 5 kept, 0 broken.`
- `uv --directory backend run --no-sync pytest -v` → `67 passed in 26.90s` (3 new evidence/immutability/timestamp tests).
Acceptance criteria:
- [x] Separate columns for recorded/document/uploaded/extracted times (`recorded_at`, `document_created_at`, `uploaded_at`, `extracted_ts`).
- [x] `sha256` unique per case version (`uq_evidence_versions_case_sha256` + immutability enforced by ORM hook and Postgres trigger).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceeding to `TASK-DB-004`.
