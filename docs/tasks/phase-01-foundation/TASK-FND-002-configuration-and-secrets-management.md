# TASK-FND-002: Configuration and secrets management

Status: NOT_STARTED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
Typed settings from environment; .env.example; keys server-side only.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md)

## Implementation Steps
1. Implement Settings (pydantic-settings)
2. Add .env.example without values; gitignore .env
3. Separate settings for truth DB URL

## Expected Files / Modules
backend/yourguilty/core/config.py, .env.example
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] App fails fast on missing required settings
- [ ] No secret appears in repo or logs

## Testing Requirements
Unit tests for settings loading; secret-scanning check in CI. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
