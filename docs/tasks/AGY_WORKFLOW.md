# AGY Task Workflow

## Owner steps (per task)
1. Pick a task whose dependencies are all `COMPLETED` in MASTER_TASK_TRACKER.md.
2. Give AGY a prompt like:
   > Read AGENTS.md, then docs/tasks/AGY_WORKFLOW.md. Your assignment is docs/tasks/<phase>/TASK-XXX-….md. Do not start before presenting a plan.
3. Review the plan; approve or correct. For security-boundary tasks (DB-004/007/008, RAG-003/008, GOV-*, TRU-002/006) review with extra care.
4. After implementation review the diff, test results and the Completion Report. Then mark status.

## AGY steps
1. Read root `AGENTS.md`.
2. Read the architecture documents referenced in the task's *Technical Context*.
3. Read the assigned task file completely.
4. Inspect the current repository state (existing files, tests, branches). Never overwrite existing working code.
5. Check dependencies: each listed task must be `COMPLETED` in the tracker; otherwise stop and report.
6. Present an implementation plan (files, order, tests, risks). Wait for approval when asked.
7. Implement only the assigned task and the minimum integration points it requires.
8. Run the task's tests and the existing suite; run import-linter/Semgrep when available.
9. Update documentation named in the task, plus any spec text that was wrong.
10. Report: changed files, test commands and results, deviations, remaining issues.
11. Update the task header status and fill the *Completion Report*; update the tracker row only after verification (`IN_REVIEW` first; the owner sets `COMPLETED`).

## Prohibitions
- Do not mark dependent tasks complete or start them.
- Do not implement other tasks in the same phase "while you are there".
- Do not silently modify unrelated subsystems, change an APPROVED decision, weaken an invariant, or edit the EMR repository.
- Do not install large dependencies, download datasets, start paid services, or commit secrets unless the task says so.
- If a task exposes an architectural problem: stop, write it under "Open issues" in ARCHITECTURAL_DECISIONS.md, and ask.

## Status meanings
`NOT_STARTED` · `IN_PROGRESS` (AGY working) · `BLOCKED` (needs input/dependency; reason written in the task) · `IN_REVIEW` (AGY finished, owner reviewing) · `COMPLETED` (verified) · `DEFERRED` (owner decision).

## Completion Report template
```
Implemented: …
Files changed: …
Tests run: <command> → <result>
Acceptance criteria: each item checked / unchecked with note
Deviations from spec: …
Open issues / follow-ups: …
```

## Parallel work
Different tasks may run in separate AGY sessions only if neither depends on the other and they do not edit the same files; coordinate via the tracker.
