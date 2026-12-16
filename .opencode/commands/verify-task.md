---
description: Verify an assigned task against its acceptance criteria, tests, docs and tracker before completion
---

Verify task `$ARGUMENTS` (if empty, identify the next unblocked task from `docs/tasks/MASTER_TASK_TRACKER.md` and confirm the target first).

Read `AGENTS.md`, `docs/tasks/AGY_WORKFLOW.md`, the task file, its Technical Context documents, and the master tracker. Confirm all dependencies are `COMPLETED` and inspect the actual code, migrations, tests, and diffs rather than trusting reports.

Run the task's relevant tests plus the backend suite from `backend` (`.\.venv\Scripts\python.exe -m pytest -q`), `ruff check .`, and `lint-imports` (and frontend test/build/type-check when frontend exists). Verify every acceptance criterion and security invariant with concrete evidence.

Report: changed files, exact commands and pass/fail/skip results, acceptance-criteria checklist, documentation/tracker gaps, deviations, and open issues. Only update the task status, Completion Report, or tracker entry when verification passes and the workflow rules allow it; never mark `COMPLETED` without passing tests. Do not commit or push unless the coordinator confirms the task is eligible under the Git policy.
