# TASK-TST-005: LangGraph recovery and duplicate-event tests

Status: NOT_STARTED
Priority: HIGH
Phase: 13
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Kill at every node and resume.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-ORC-011](../phase-08-orchestration/TASK-ORC-011-scripted-fake-agents-and-orchestration-test-suite.md)

## Implementation Steps
1. Crash-injection harness
2. Compare final logs
3. Duplicate submit tests

## Expected Files / Modules
backend/tests/orchestration/test_recovery.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Identical final log for every kill point

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
