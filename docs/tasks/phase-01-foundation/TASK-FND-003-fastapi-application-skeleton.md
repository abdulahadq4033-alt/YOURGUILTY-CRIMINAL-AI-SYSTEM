# TASK-FND-003: FastAPI application skeleton

Status: COMPLETED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
Minimal app with health endpoint, error format (RFC 7807), versioned router.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md), [TASK-FND-002](../phase-01-foundation/TASK-FND-002-configuration-and-secrets-management.md)

## Implementation Steps
1. Create app factory and /health
2. Add exception handlers producing problem+json
3. Uniform 404 for missing and unauthorized

## Expected Files / Modules
backend/yourguilty/api/app.py, errors.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] GET /health returns 200
- [x] Errors follow problem+json
- [x] Unauthorized and missing share one response shape

## Testing Requirements
API tests with TestClient. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Created FastAPI application factory (`create_app`), `/health` and versioned `/api/v1/health` endpoints in `backend/yourguilty/api/app.py`, RFC 7807 `application/problem+json` models and uniform 404 exception handlers (`INV-11`) in `backend/yourguilty/api/errors.py`, and API TestClient tests in `backend/tests/test_api.py`.
Files changed:
- Added `backend/yourguilty/api/errors.py`, `backend/yourguilty/api/app.py`, `backend/tests/test_api.py`
- Updated `backend/pyproject.toml` and `backend/uv.lock` (`fastapi==0.168.0`, `uvicorn==0.56.0`, `httpx==0.29.0`)
- Updated `docs/tasks/phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-003` → `COMPLETED`, Phase 01 Completed → `3`)
Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 29 files, 17 dependencies. Contracts: 5 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -v` → `40 passed in 141.76s` (7 API tests + 10 config tests + 6 boundary tests + 17 package smoke tests)
Acceptance criteria:
- [x] `GET /health` returns 200 (both `/health` and `/api/v1/health` verified).
- [x] Errors follow `problem+json` (`application/problem+json` with RFC 7807 fields for 404/422/500).
- [x] Unauthorized and missing share one response shape (`ResourceNotFoundError`, `UnauthorizedAccessError`, HTTP 403, and HTTP 404 all emit uniform 404 `problem+json`).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceeding to `TASK-FND-004`.
