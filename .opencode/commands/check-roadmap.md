---
description: Reconcile the master tracker with repository evidence and identify the next unblocked dependency-ordered task
---

Reconcile `docs/tasks/MASTER_TASK_TRACKER.md` with actual repository evidence for `$ARGUMENTS` (default: whole project). Read `AGENTS.md` and `docs/tasks/AGY_WORKFLOW.md`, then inspect task files, source code, migrations, tests, and recent commits rather than trusting existing status rows.

For each task you inspect, verify that `COMPLETED` has real implementation, passing tests, an updated Completion Report, and matching tracker status. Report discrepancies, stale counts, blocked tasks and missing evidence. Then identify the next unblocked task in dependency order, summarize its objective/dependencies/risks, and note whether it touches a security boundary requiring extra care.

Do not mark tasks complete or change roadmap statuses unless verification evidence exists and the workflow permits the update. Do not implement other tasks while checking the roadmap.
