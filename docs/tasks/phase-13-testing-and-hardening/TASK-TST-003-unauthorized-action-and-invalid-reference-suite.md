# TASK-TST-003: Unauthorized-action and invalid-reference suite

Status: NOT_STARTED
Priority: HIGH
Phase: 13
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Extended adversarial action tests.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-GOV-011](../phase-07-governance/TASK-GOV-011-governance-test-suite.md)

## Implementation Steps
1. Role/phase/token matrix
2. Reference attacks
3. Stale version/duplicates

## Expected Files / Modules
backend/tests/security/test_actions.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] All rejected with correct codes

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
