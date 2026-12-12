# TASK-TST-007: Agent metric implementations

Status: NOT_STARTED
Priority: MEDIUM
Phase: 13
Scope: MVP
Estimated Complexity: LARGE

## Objective
Implement metrics from AGENT_EVALUATION.md.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-TRL-005](../phase-10-trial-integration/TASK-TRL-005-replay-and-benchmark-harness.md)

## Implementation Steps
1. Metric functions with labels
2. Reports per run
3. Optional DeepEval/Ragas adapters

## Expected Files / Modules
backend/yourguilty/evaluation/metrics/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Each documented metric computed or marked N/A with reason

## Testing Requirements
Metric unit tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
