# TASK-FND-001: Repository layout, tooling and module boundaries

Status: COMPLETED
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
- [x] `pytest` runs (empty suite passes)
- [x] import-linter fails if agents import truth (demonstrated by a failing example test)
- [x] Existing frontend code untouched

## Testing Requirements
Contract tests for import-linter rules. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Created the Python 3.12 (`uv` + `uv.lock`) modular monolith backend skeleton under `backend/yourguilty/`, configured `ruff`, `pytest`, and `import-linter` (`backend/.importlinter`), and added smoke + boundary contract tests without introducing business logic.
Files changed:
- Added `.gitignore`
- Added `backend/pyproject.toml`, `backend/.python-version`, `backend/uv.lock`, `backend/.importlinter`
- Added `backend/yourguilty/__init__.py` and package `__init__.py` files for `domain`, `core`, `store`, `permissions`, `case_intelligence` (`ingest`, `retrieval`), `truth`, `providers`, `harness`, `governance`, `orchestration`, `agents`, `api` (`admin`), and `evaluation`
- Added `backend/tests/__init__.py`, `backend/tests/test_smoke.py`, `backend/tests/test_import_boundaries.py`
- Updated `docs/tasks/phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-001` status row → `COMPLETED`, Phase 01 Completed count → `1`)
Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 17 files, 0 dependencies. Contracts: 5 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -v` → `23 passed in 25.61s` (17 package import smoke tests + 1 real codebase boundary check + 4 negative boundary tests proving `agents -> truth`, `api -> truth`, `domain -> store`, and `agents -> store` fail `lint-imports` + 1 positive test allowing `api.admin`/`evaluation -> truth`).
Acceptance criteria:
- [x] `pytest` runs (smoke + contract suite passes: 23/23 passed).
- [x] `import-linter` fails if `agents` imports `truth` (verified by `test_import_linter_rejects_forbidden_imports` in `backend/tests/test_import_boundaries.py`).
- [x] Existing frontend code untouched (`tools/pixel-studio` and all existing docs/audit files preserved untouched).
Deviations from spec:
- Used `import-linter` `protected` contract for `yourguilty.truth` (`allowed_importers`: `yourguilty.truth`, `yourguilty.api.admin`, `yourguilty.evaluation`) plus `forbidden` contracts for `domain` purity/I/O isolation, `store` layering, and `agents` direct-store prevention.
- Added root `.gitignore` so `.venv/` and Python/tool caches are not tracked.
- `docs/TOOLING_CONFIGURATION.md` and `docs/MASTER_ARCHITECTURE.md` needed no edits.
Open issues / follow-ups:
- Owner approved `TASK-FND-001` completion; ready to proceed with `TASK-FND-002` plan review.
