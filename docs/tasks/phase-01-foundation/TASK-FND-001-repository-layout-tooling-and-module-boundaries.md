# TASK-FND-001: Repository layout, tooling and module boundaries

Status: NOT_STARTED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Create the backend skeleton with enforced module boundaries (import-linter) and dev tooling.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-AUD-006](../phase-00-repository-audit/TASK-AUD-006-dry-run-agy-workflow-on-the-documentation.md)

## Implementation Steps
1. Create backend/yourguilty package dirs per MASTER_ARCHITECTURE
2. Configure ruff, pytest, import-linter contracts (truth isolation, domain purity)
3. Pin Python 3.12 and dependency manager

## Expected Files / Modules
backend/pyproject.toml, backend/yourguilty/*/__init__.py, backend/.importlinter
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] `pytest` runs (empty suite passes)
- [ ] import-linter fails if agents import truth (demonstrated by a failing example test)
- [ ] Existing frontend code untouched

## Testing Requirements
Contract tests for import-linter rules. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
