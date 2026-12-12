# TASK-DB-007: Hidden-truth schema, role and privilege tests

Status: NOT_STARTED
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
- [ ] App-role SELECT on truth.* fails
- [ ] Connection settings for truth only exist in truth/eval modules

## Testing Requirements
Privilege tests (INV-03). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
