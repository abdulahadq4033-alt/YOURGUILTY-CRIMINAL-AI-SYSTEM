# TASK-HAR-009: Tool registry with permission scoping

Status: NOT_STARTED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Declared tools with scopes and budgets.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-001](../phase-06-agent-harness/TASK-HAR-001-agentpolicy-executionlimits-and-policy-registry-format.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Tool spec model
2. Authorization check per call
3. Tool results are proposals or authorized reads

## Expected Files / Modules
backend/yourguilty/harness/tools.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Tool not in policy cannot be invoked
- [ ] Budgets enforced

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
