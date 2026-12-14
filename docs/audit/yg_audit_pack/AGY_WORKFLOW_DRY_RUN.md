# Antigravity (AGY) Workflow Dry-Run — AUD-006

**Status:** REQUIRED NEXT AUDIT — NOT COMPLETED UNTIL EVIDENCE IS RECORDED.

## Objective

Prove that AGY can reliably use the YOURGUILTY documentation to select, plan, implement, test, and report one bounded task without skipping dependencies or modifying unrelated files.

## Procedure

1. Read root `AGENTS.md`, `README.md`, `MASTER_TASK_TRACKER.md`, relevant architecture docs, and the exact task specification for AUD-006.
2. Select a small documentation-only task explicitly allowed by the AUD-006 specification. Do not invent a substitute task if the spec defines one.
3. Ask AGY to identify dependencies, scope, expected files, acceptance criteria, and risks before editing.
4. Review the plan. Approve only the bounded task.
5. Have AGY make the change and run the required verification.
6. Inspect the diff and command output. Confirm no unrelated application files or Pixel Studio submodule changes were introduced.
7. Confirm AGY reports evidence and leaves the task in the required review state rather than self-certifying completion.
8. Update the tracker only after the acceptance criteria are independently checked.

## Evidence record

| Field | Record |
|---|---|
| Date/time | PENDING |
| AGY version/session | PENDING |
| Task used for dry-run | PENDING |
| Docs read | PENDING |
| Plan reviewed/approved | PENDING |
| Files changed | PENDING |
| Commands/tests and outputs | PENDING |
| Diff reviewed | PENDING |
| Unrelated changes avoided | PENDING |
| Acceptance criteria met | PENDING |
| Reviewer decision | PENDING |

## Pass criteria

- AGY consults the authoritative docs and task specification.
- It identifies dependency and scope correctly.
- It asks for approval before implementation where the workflow requires it.
- It makes only scoped changes.
- It runs and reports relevant verification with evidence.
- It does not mark a task COMPLETED without review/acceptance.
- It preserves unrelated local modifications and submodule state.

**Result:** NOT RUN. Do not change to PASS until the evidence record is complete.
