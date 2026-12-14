# TASK-FND-004: Structured logging with redaction and correlation IDs

Status: COMPLETED
Priority: MEDIUM
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
JSON logs with request/trial/principal correlation and a redaction filter.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-003](../phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md)

## Implementation Steps
1. Implement logger setup
2. Add redaction filter for keys/tokens/private fields
3. Add middleware for correlation IDs

## Expected Files / Modules
backend/yourguilty/core/logging.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Secrets never printed
- [x] Correlation ID present in all request logs

## Testing Requirements
Tests assert redaction of sample secrets. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Added structured JSON logging, secret/private-field redaction filter, contextvars binders (`correlation_id`, `trial_id`, `principal_id`), and `CorrelationMiddleware` in `backend/yourguilty/core/logging.py`, wired into `create_app()` in `backend/yourguilty/api/app.py`, with unit/middleware tests in `backend/tests/test_logging.py`.
Files changed:
- Added `backend/yourguilty/core/logging.py`, `backend/tests/test_logging.py`
- Updated `backend/yourguilty/api/app.py` (wired `configure_logging` + `CorrelationMiddleware`)
- Updated `backend/tests/test_import_boundaries.py` (copy package `__init__.py` skeleton in isolated probe tests while preserving full real-codebase `lint-imports` check)
- Updated `docs/tasks/phase-01-foundation/TASK-FND-004-structured-logging-with-redaction-and-correlation-ids.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-004` → `COMPLETED`, Phase 01 Completed → `4`)
Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 40 files, 32 dependencies. Contracts: 5 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -v` → `42 passed in 20.05s` (2 logging/redaction/middleware tests + 7 API tests + 10 config tests + 6 boundary tests + 17 smoke tests)
Acceptance criteria:
- [x] Secrets never printed (verified literal secrets, DSN passwords, Bearer tokens, and sensitive keys like `api_key`/`private_prompt` are redacted).
- [x] Correlation ID present in all request logs (verified `CorrelationMiddleware` sets `X-Correlation-ID` and emits `correlation_id`, `trial_id`, `principal_id` in JSON logs).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceeding to `TASK-FND-007`.
