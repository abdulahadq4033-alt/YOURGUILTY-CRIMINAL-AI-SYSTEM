# TASK-DB-008: PermissionService core

Status: NOT_STARTED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: LARGE

## Objective
Implement allowed_evidence_ids, can_read_*, record cursor and label propagation per governance/AGENT_PERMISSIONS.md.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-004](../phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md), [TASK-DB-005](../phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md)

## Implementation Steps
1. Implement role default rules and grant/disclosure/admission resolution
2. Implement label intersection helper
3. Cache only per principal+state_version

## Expected Files / Modules
backend/yourguilty/permissions/service.py, labels.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Matches default access table for every role
- [ ] Derived labels never exceed source scopes
- [ ] Uniform not_available behavior

## Testing Requirements
Unit + property tests (permission monotonicity: more grants never reduce access; derived ⊆ sources). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
