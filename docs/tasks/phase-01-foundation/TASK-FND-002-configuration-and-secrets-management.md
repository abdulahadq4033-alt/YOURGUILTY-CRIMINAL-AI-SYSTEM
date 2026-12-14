# TASK-FND-002: Configuration and secrets management

Status: COMPLETED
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
- [x] App fails fast on missing required settings
- [x] No secret appears in repo or logs

## Testing Requirements
Unit tests for settings loading; secret-scanning check in CI. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Added typed `AppSettings` (`Settings`) and isolated `TruthSettings` using `pydantic-settings` in `backend/yourguilty/core/config.py`, plus root `.env.example` with empty placeholders and unit tests in `backend/tests/test_config.py`.
Files changed:
- Added `backend/yourguilty/core/config.py`
- Added `.env.example`
- Added `backend/tests/test_config.py`
- Updated `backend/pyproject.toml` and `backend/uv.lock` (`pydantic==2.14.4`, `pydantic-settings==2.16.4`)
- Updated `docs/tasks/phase-01-foundation/TASK-FND-002-configuration-and-secrets-management.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-002` → `COMPLETED`, Phase 01 Completed → `2`)
Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 24 files, 6 dependencies. Contracts: 5 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -v` → `33 passed in 92.23s` (10 config & `.env.example` tests + 6 import-linter boundary tests + 17 package smoke tests)
Acceptance criteria:
- [x] App fails fast on missing required settings (`ValidationError` on missing/blank `DATABASE_URL`, `QDRANT_URL`, or `TRUTH_DATABASE_URL`).
- [x] No secret appears in repo or logs (`SecretStr` masking, `safe_summary()`, `.env.example` empty-value test, and `AppSettings` ignoring `TRUTH_DATABASE_URL`).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceed to `TASK-FND-003`.
