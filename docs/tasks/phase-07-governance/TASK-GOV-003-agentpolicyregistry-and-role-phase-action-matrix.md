# TASK-GOV-003: AgentPolicyRegistry and role/phase/action matrix

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Authoritative matrix from docs as config.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-001](../phase-07-governance/TASK-GOV-001-action-schemas-and-envelope.md), [TASK-HAR-001](../phase-06-agent-harness/TASK-HAR-001-agentpolicy-executionlimits-and-policy-registry-format.md)

## Implementation Steps
1. Encode matrix
2. Validate completeness at startup
3. Expose lookup API

## Expected Files / Modules
backend/yourguilty/governance/policy_registry.py, config/policies/matrix.yaml
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Every action/role/phase combination defined or denied explicitly

## Testing Requirements
Matrix tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
