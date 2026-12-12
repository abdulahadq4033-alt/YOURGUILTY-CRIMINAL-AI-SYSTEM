# TASK-TRL-007: Provider comparison runs A–D

Status: NOT_STARTED
Priority: LOW
Phase: 10
Scope: OPTIONAL
Estimated Complexity: MEDIUM

## Objective
Run all-Grok, all-Groq, all-local, mixed benchmarks.

## Technical Context
Trial integration (orchestration/TRIAL_LIFECYCLE.md, api/*.md). Related documents: orchestration/TRIAL_LIFECYCLE.md, api/*.md.

## Dependencies
[TASK-TRL-005](../phase-10-trial-integration/TASK-TRL-005-replay-and-benchmark-harness.md)

## Implementation Steps
1. Create four configs
2. Run N repetitions each
3. Produce comparison report

## Expected Files / Modules
backend/yourguilty/bench/configs/, docs/evaluation/PROVIDER_RESULTS.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Same case/prompts/seeds; adaptations listed

## Testing Requirements
Report reproducible. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/TRIAL_LIFECYCLE.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Clients cannot submit agent actions; benchmark mode has no fallback.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
