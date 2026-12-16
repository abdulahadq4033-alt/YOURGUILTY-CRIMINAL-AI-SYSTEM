---
description: Run backend/frontend test suites, lint and architecture-boundary checks and report exact results
---

Run the YOURGUILTY verification suite for `$ARGUMENTS` (default: the current task/repository state).

From `backend`, run:
- `.\.venv\Scripts\python.exe -m pytest -q`
- `.\.venv\Scripts\ruff.exe check .`
- `.\.venv\Scripts\lint-imports.exe`

If live PostgreSQL privilege tests are required for the current task and the dedicated local YOURGUILTY test environment variables are configured, run them with the documented live-test flags; never print credentials or connection URLs. If a frontend exists, also run its test, type-check, and build commands.

Report the exact commands, passed/failed/skipped counts, and each failure with file/line and root cause. Do not weaken, skip, or delete tests to get green results, and do not mark any task complete while tests fail. Fix only regressions clearly caused by the current task, or report unrelated failures for the coordinator.
