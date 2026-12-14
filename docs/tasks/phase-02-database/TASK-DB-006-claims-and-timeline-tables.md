# TASK-DB-006: Claims and timeline tables

Status: COMPLETED
Priority: MEDIUM
Phase: 2
Scope: MVP
Estimated Complexity: SMALL

## Objective
claims, claim_evidence, events_timeline with labels.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md)

## Implementation Steps
1. Models + migration
2. Label column required on claims
3. Indexes per DATA_MODEL.md

## Expected Files / Modules
backend/yourguilty/store/models/claims.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Claims require label and source reference
- [x] Link relation enum enforced

## Testing Requirements
Model tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented `claims`, `claim_evidence`, and `events_timeline` with mandatory visibility labels, a required source trial event on claims, a required structured `source_ref` on timeline rows, enum-checked link relations (`supports`/`contradicts`/`context`), and the indexes from `DATA_MODEL.md`.

Files changed: `backend/yourguilty/domain/enums.py` (ClaimStatus, ClaimRelation, ClaimAssessment), `backend/yourguilty/store/models/claims.py`, `backend/yourguilty/store/models/__init__.py`, `backend/alembic/versions/0006_claims_and_timeline.py`, `backend/tests/test_db_claims.py`.

Verification: `test_db_claims.py` 4 passed (label/source-event enforcement, relation enum, uniqueness/cascade, timeline provenance); migration applied to the live Postgres database; full backend suite 79 passed, 4 skipped; ruff clean.

Deviations: none from `DATA_MODEL.md`; the migration is a new additive revision (`0006_claims_and_timeline`) on top of `0005_trial_tables`. Open issues: none.
