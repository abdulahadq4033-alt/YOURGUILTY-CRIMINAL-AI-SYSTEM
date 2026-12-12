# TASK-CRT-010: Asset pipeline and licensing record

Status: NOT_STARTED
Priority: LOW
Phase: 12
Scope: OPTIONAL
Estimated Complexity: SMALL

## Objective
Author/manage sprites and record licenses.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-003](../phase-12-courtroom-presentation/TASK-CRT-003-scene-and-sprite-system-with-placeholder-assets.md)

## Implementation Steps
1. Authoring workflow (Pixel Studio optional)
2. Atlas export script
3. assets/LICENSES.md

## Expected Files / Modules
frontend/assets/, assets/LICENSES.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Every asset has a license entry

## Testing Requirements
Lint check for license file. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
