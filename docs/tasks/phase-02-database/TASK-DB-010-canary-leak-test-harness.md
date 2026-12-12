# TASK-DB-010: Canary leak-test harness

Status: NOT_STARTED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Reusable tooling to plant canary tokens and scan artifacts.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Fixture generating cases with canaries in private evidence/truth fields
2. Scanner for strings in prompts, events, memories, logs, checkpoints
3. Pytest plugin/helpers

## Expected Files / Modules
backend/tests/support/canary.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Scanner detects an intentionally leaked canary
- [ ] Gate G1 uses it

## Testing Requirements
Self-test with deliberate leak. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
