# Open Items and Build Gate

## Immediate implementation gate

The task dependency record identifies `TASK-FND-001` as depending on `TASK-AUD-006`. Therefore:

1. Execute AUD-006 and record evidence in `AGY_WORKFLOW_DRY_RUN.md`.
2. Mark AUD-006 complete only after its acceptance criteria are verified and the tracker is updated.
3. Prepare and review the plan for FND-001.
4. Implement the foundation as a bounded task; run tests and inspect the diff.

## Non-blocking workstreams

- AUD-002 and AUD-003 may proceed alongside foundation work, unless a specific finding blocks a specific dependency or package choice.
- AUD-004 and AUD-005 are research work; they should not block repository foundation.
- AUD-007 is needed before committing to provider-specific integrations, not before creating a provider-neutral interface.
- AUD-008 should resolve concrete blocking decisions as they arise, not become a general pause on development.
- EMR reuse tasks require the actual EMR source repository/archive and should not block unrelated foundation work.

## Open decision log

| Decision | Options | Owner | Needed by task | Status | Evidence / rationale |
|---|---|---|---|---|---|
| Python dependency manager | uv / other | | FND-001 | OPEN | |
| Database migration approach | | | database phase | OPEN | |
| Model provider capability policy | | | provider integration | OPEN | |
| Courtroom renderer | React / PixiJS / Godot hybrid | | frontend/presentation | OPEN | |
| Dataset inclusion policy | | | dataset ingestion | OPEN | |

## Rule for AGY

Do not wait for every open item to be resolved. Identify the exact task affected by an unresolved decision. If it does not block the current task, record it and continue. Do not make irreversible architecture choices where a documented decision remains open.
