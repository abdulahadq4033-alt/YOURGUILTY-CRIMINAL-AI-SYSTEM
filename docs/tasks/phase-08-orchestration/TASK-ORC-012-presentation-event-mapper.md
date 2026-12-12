# TASK-ORC-012: Presentation event mapper

Status: NOT_STARTED
Priority: MEDIUM
Phase: 8
Scope: MVP
Estimated Complexity: SMALL

## Objective
Map committed events to spectator events with semantic enums.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-002](../phase-08-orchestration/TASK-ORC-002-event-log-service-and-spectator-event-schema.md)

## Implementation Steps
1. Mapper per EVENT_CONTRACTS.md
2. Enum validation
3. Golden-file tests

## Expected Files / Modules
backend/yourguilty/orchestration/presentation_map.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Every public event type has a mapping test

## Testing Requirements
Golden-file tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
