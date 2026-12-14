# YOURGUILTY Audit Handoff

These files belong directly in `docs/audit/`.

## Important status rule

This pack is an audit handoff and reporting scaffold, not proof that every audit has been executed. Only findings supported by repository evidence or a reproducible command should be marked VERIFIED. Keep unknowns as PENDING / NOT VERIFIED. Do not overwrite `REPO_STATE.md`, which records the completed AUD-001 repository audit; `REPOSITORY_STATE.md` in this pack is a separate supplemental snapshot.

## How to use

1. Extract this ZIP directly into `YOURGUILTY/docs/audit/`.
2. Have Antigravity read these files together with the corresponding task specifications in `docs/tasks/` and the architecture documents.
3. Update each report only after performing the checks. Record commands, dates, outputs, versions, and evidence paths.
4. AUD-006 is the immediate dependency for TASK-FND-001. Unrelated audits must not block foundation work.
