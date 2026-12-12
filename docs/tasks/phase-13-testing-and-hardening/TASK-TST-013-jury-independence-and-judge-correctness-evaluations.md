# TASK-TST-013: Jury independence and judge correctness evaluations

Status: NOT_STARTED
Priority: MEDIUM
Phase: 13
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Evaluate with real-model runs.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-TRL-001](../phase-10-trial-integration/TASK-TRL-001-end-to-end-trial-runner-on-the-golden-case.md), [TASK-AGT-009](../phase-09-specialist-agents/TASK-AGT-009-jury-agents-a-b-c.md)

## Implementation Steps
1. Perturbation tests for jurors
2. Rule-oracle scenarios for judge
3. Report

## Expected Files / Modules
backend/tests/eval/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Metrics reported with variance

## Testing Requirements
Eval scripts. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
