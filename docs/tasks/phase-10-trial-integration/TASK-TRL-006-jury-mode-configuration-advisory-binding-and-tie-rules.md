# TASK-TRL-006: Jury mode configuration (advisory/binding) and tie rules

Status: NOT_STARTED
Priority: MEDIUM
Phase: 10
Scope: MVP
Estimated Complexity: SMALL

## Objective
Config-driven jury behavior.

## Technical Context
Trial integration (orchestration/TRIAL_LIFECYCLE.md, api/*.md). Related documents: orchestration/TRIAL_LIFECYCLE.md, api/*.md.

## Dependencies
[TASK-TRL-001](../phase-10-trial-integration/TASK-TRL-001-end-to-end-trial-runner-on-the-golden-case.md)

## Implementation Steps
1. Config schema
2. Executor behavior per mode
3. Tie handling

## Expected Files / Modules
backend/yourguilty/orchestration/jury_rules.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Both modes produce valid verdicts

## Testing Requirements
Tests for each mode. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/TRIAL_LIFECYCLE.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Clients cannot submit agent actions; benchmark mode has no fallback.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
