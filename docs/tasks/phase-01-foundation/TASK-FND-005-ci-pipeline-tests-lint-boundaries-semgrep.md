# TASK-FND-005: CI pipeline: tests, lint, boundaries, Semgrep

Status: NOT_STARTED
Priority: MEDIUM
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
Automated checks on every change.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md)

## Implementation Steps
1. Create CI workflow (pytest, ruff, import-linter)
2. Add Semgrep with a minimal ruleset (rules licensing UNVERIFIED)
3. Fail on any check failure

## Expected Files / Modules
.github/workflows/ci.yml
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] All checks run on PR
- [ ] Failing import-linter blocks merge

## Testing Requirements
CI run on a branch with a deliberate violation shows failure. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
