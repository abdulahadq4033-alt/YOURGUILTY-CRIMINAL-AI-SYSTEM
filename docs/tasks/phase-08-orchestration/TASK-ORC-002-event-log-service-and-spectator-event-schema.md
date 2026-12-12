# TASK-ORC-002: Event log service and spectator event schema

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Append API, projections, public-event mapper contract (schema frozen for frontend).

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-DB-005](../phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md), [TASK-GOV-009](../phase-07-governance/TASK-GOV-009-authorized-executor.md)

## Implementation Steps
1. Event types and payload models
2. Projection of public stream (no private channels)
3. Schema version

## Expected Files / Modules
backend/yourguilty/orchestration/events.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Public stream excludes private/record-only events
- [ ] Schema documented in frontend/EVENT_CONTRACTS.md

## Testing Requirements
Tests (INV-13). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
