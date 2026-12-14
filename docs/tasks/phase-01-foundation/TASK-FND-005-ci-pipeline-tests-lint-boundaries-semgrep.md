# TASK-FND-005: CI pipeline: tests, lint, boundaries, Semgrep

Status: IN_REVIEW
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
- [x] All checks run on PR
- [x] Failing import-linter blocks merge

## Testing Requirements
CI run on a branch with a deliberate violation shows failure. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Created GitHub Actions CI workflow (`.github/workflows/ci.yml`), project-owned Semgrep security ruleset (`.semgrep/security.yml`) avoiding third-party registry license uncertainty, and CI/Semgrep config tests (`backend/tests/test_ci_config.py`).
Files changed:
- Added `.github/workflows/ci.yml`, `.semgrep/security.yml`, `backend/tests/test_ci_config.py`
- Updated `docs/tasks/phase-01-foundation/TASK-FND-005-ci-pipeline-tests-lint-boundaries-semgrep.md` (`Status: IN_REVIEW`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-005` status row → `IN_REVIEW`)
Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 45 files, 50 dependencies. Contracts: 5 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -v` → `51 passed in 16.10s` (2 CI/Semgrep config tests + 7 domain tests + 2 logging tests + 7 API tests + 10 config tests + 6 boundary tests + 17 smoke tests)
Acceptance criteria:
- [x] All checks run on PR (`.github/workflows/ci.yml` triggers on `pull_request` and runs `ruff`, `lint-imports --no-cache`, `pytest`, and `semgrep` with `--error`).
- [x] Failing `import-linter` blocks merge (`lint-imports` runs without `continue-on-error`; failure behavior verified locally via `test_import_boundaries.py`).
Deviations from spec:
- Used project-owned `.semgrep/security.yml` ruleset (`INV-03`, `INV-09`, `eval`/`exec`) instead of unverified third-party Semgrep registry packs.
Open issues / follow-ups:
- Live GitHub Actions PR execution and `ubuntu-latest` `semgrep` CLI run remain unverified until a PR branch is pushed to GitHub; marked `IN_REVIEW` for owner verification.
