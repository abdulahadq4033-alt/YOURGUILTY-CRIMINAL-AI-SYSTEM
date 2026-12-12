# TASK-CRT-001: Courtroom renderer decision spike (ADR-012)

Status: NOT_STARTED
Priority: HIGH
Phase: 12
Scope: RESEARCH
Estimated Complexity: MEDIUM

## Objective
Build the same ~20-second scene in the top candidates and record effort/performance/integration findings.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-FE-001](../phase-11-frontend/TASK-FE-001-frontend-shell-routing-and-generated-api-client.md), [TASK-ORC-012](../phase-08-orchestration/TASK-ORC-012-presentation-event-mapper.md)

## Implementation Steps
1. Define the scene (talk, objection, evidence reveal, camera shake)
2. Prototype React+Canvas/PixiJS and Godot (if still candidates)
3. Write findings; owner approves decision

## Expected Files / Modules
docs/audit/RENDERER_SPIKE.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Decision recorded in ARCHITECTURAL_DECISIONS.md with status APPROVED or NOT APPROVED

## Testing Requirements
Prototype demos committed under prototypes/. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
