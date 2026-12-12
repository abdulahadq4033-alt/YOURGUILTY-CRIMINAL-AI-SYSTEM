# AGENTS.md — YOURGUILTY (instructions for Google Antigravity / any coding agent)

YOURGUILTY is an AI-vs-AI fictional courtroom simulation. The specification lives in `docs/`. **Do not invent architecture; read it.**

## Mandatory reading order for every task
1. `docs/README.md` (status labels, terminology)
2. `docs/MASTER_ARCHITECTURE.md` and `docs/ARCHITECTURAL_DECISIONS.md`
3. The architecture documents named in the task's *Technical Context*
4. The assigned task file in `docs/tasks/phase-*/` and `docs/tasks/AGY_WORKFLOW.md`

## Hard rules
- Implement **only the assigned task** and its necessary integration points. Never implement other tasks of the phase.
- Check the task's *Dependencies*; if any are not `COMPLETED` in `docs/tasks/MASTER_TASK_TRACKER.md`, stop and report.
- Present an implementation plan before writing code. Wait for approval if the task touches a security boundary.
- Never change an `APPROVED` decision in `docs/ARCHITECTURAL_DECISIONS.md`. If a task reveals a problem, document it (append to "Open issues" in that file) and ask.
- Security invariants (docs/governance/SECURITY_POLICIES.md) are non-negotiable: no agent receives content before the PermissionService authorizes it; the Hidden Truth store is never imported outside `truth/`; agents never mutate trial state directly; API keys stay server-side.
- Do not modify the EMR source project. Do not download full datasets. Do not start paid services.
- Never mark a task `COMPLETED` without passing the task's tests; fill the task's *Completion Report* with what was actually done.
- Do not fabricate facts about libraries, APIs, licenses or datasets. Mark unknowns `UNVERIFIED`.

## Task status updates
Update the task file header and the matching row in `docs/tasks/MASTER_TASK_TRACKER.md` only after verification. Do not mark dependent tasks.
