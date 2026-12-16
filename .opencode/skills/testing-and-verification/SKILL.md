---
name: Testing and Verification
description: Use when writing or running tests, verifying a task's acceptance criteria before completion, or updating task/tracker status after implementation.
---

# Testing and Verification

Read `docs/evaluation/TESTING_STRATEGY.md`, the task file and its Acceptance Criteria, `docs/tasks/AGY_WORKFLOW.md`, and `docs/governance/SECURITY_POLICIES.md` before marking work complete.

## Standards
- Tests must exercise real behavior, not substitute mocks for the feature under test. Use deterministic, cost-free temporary files/data and fakes only at external system boundaries.
- For each task cover happy paths, failure/rollback paths, authorization/isolation, tampered/corrupt/hostile inputs, boundary limits, and provenance/immutability/idempotency where relevant.
- Security invariants INV-01..INV-13 each need automated evidence; preserve existing canary, boundary, permission-leak, and hidden-truth tests. Never weaken assertions, delete tests, skip security checks, or silently mark skips as passes.
- Live PostgreSQL privilege tests run only with dedicated local test DBs and the documented flag/flags when the task requires them; otherwise report them as skipped. Never print secrets/connection URLs in test output or reports.
- No task is `COMPLETED` until the task's tests and acceptance criteria pass. Fix regressions first. If blocked, report accurately and leave status unchanged.

## Commands (from `backend`)
- Targeted: `.\.venv\Scripts\python.exe -m pytest -q tests/<target>.py`
- Full suite: `.\.venv\Scripts\python.exe -m pytest -q`
- Lint: `.\.venv\Scripts\ruff.exe check .`
- Architecture boundaries: `.\.venv\Scripts\lint-imports.exe`
- Frontend (once it exists): its configured test/type-check/build commands.
- Live PostgreSQL privilege tests: only when required and properly configured in the dedicated local test environment.

## Completion workflow
1. Verify all acceptance criteria with concrete test/command evidence.
2. Update affected docs named by the task/integration changes, including any incorrect spec text.
3. Fill the task's Completion Report: implemented summary, files changed, exact commands and passed/failed/skipped counts, acceptance checklist, deviations, open issues/follow-ups.
4. Update the task header status and matching `docs/tasks/MASTER_TASK_TRACKER.md` row/count only after verification passes. Do not mark dependent tasks complete or start them.
5. Record the commit hash in the task tracker or completion report once the coordinator commits.
6. Report untested risks and honest limitations (for example OCR/media or skipped live tests).
