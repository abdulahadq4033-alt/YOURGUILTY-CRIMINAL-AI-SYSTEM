# TASK-TRL-008: Post-trial truth comparison (evaluation-only)

Status: NOT_STARTED
Priority: LOW
Phase: 10
Scope: MVP
Estimated Complexity: SMALL

## Objective
Compare verdict/findings with labels after the trial ends.

## Technical Context
Trial integration (orchestration/TRIAL_LIFECYCLE.md, api/*.md). Related documents: orchestration/TRIAL_LIFECYCLE.md, api/*.md.

## Dependencies
[TASK-TRU-002](../phase-05-truth-engine/TASK-TRU-002-truth-store-implementation-and-isolation-tests.md), [TASK-TRL-002](../phase-10-trial-integration/TASK-TRL-002-verdict-report-generator.md)

## Implementation Steps
1. Evaluation module with truth role access
2. Compare against labels
3. Optional reveal payload

## Expected Files / Modules
backend/yourguilty/evaluation/truth_compare.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Never callable during a running trial

## Testing Requirements
Test asserts rejection while trial active. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/TRIAL_LIFECYCLE.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Clients cannot submit agent actions; benchmark mode has no fallback.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
