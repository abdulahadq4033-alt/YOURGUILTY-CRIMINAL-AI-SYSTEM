# TASK-TRU-005: Reference integrity and perception-feasibility validators

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
IDs resolve; beliefs only about perceivable/told events; evidence origins linked.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-004](../phase-05-truth-engine/TASK-TRU-004-timeline-and-world-validators.md)

## Implementation Steps
1. Implement checks
2. Aggregate validation report
3. Fail publication on any error

## Expected Files / Modules
backend/yourguilty/truth/validators/integrity.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Injected dangling ID or impossible belief detected

## Testing Requirements
Mutation tests on golden case. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
