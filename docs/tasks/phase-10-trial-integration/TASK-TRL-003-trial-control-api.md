# TASK-TRL-003: Trial control API

Status: NOT_STARTED
Priority: HIGH
Phase: 10
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Create/start/pause/resume/step/cancel endpoints.

## Technical Context
Trial integration (orchestration/TRIAL_LIFECYCLE.md, api/*.md). Related documents: orchestration/TRIAL_LIFECYCLE.md, api/*.md.

## Dependencies
[TASK-TRL-001](../phase-10-trial-integration/TASK-TRL-001-end-to-end-trial-runner-on-the-golden-case.md), [TASK-FND-003](../phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md)

## Implementation Steps
1. Implement endpoints
2. Background execution
3. State queries

## Expected Files / Modules
backend/yourguilty/api/routes/trials.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Controls match API_CONTRACTS.md
- [ ] No client route to submit agent actions

## Testing Requirements
API tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/TRIAL_LIFECYCLE.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Clients cannot submit agent actions; benchmark mode has no fallback.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
