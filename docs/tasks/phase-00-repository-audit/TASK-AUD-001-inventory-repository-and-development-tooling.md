# TASK-AUD-001: Inventory repository and development tooling

Status: COMPLETED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Record the real state of the YOURGUILTY repository and AGY environment before any change.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
None

## Implementation Steps
1. List existing files/directories and any existing frontend code (do not modify)
2. Record installed MCP servers/agent skills actually present
3. Write docs/audit/REPO_STATE.md with findings

## Expected Files / Modules
docs/audit/REPO_STATE.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Report lists existing frontend code paths or states none exists
- [x] MCP/skills section distinguishes installed vs not installed
- [ ] No files outside docs/audit changed _(only `TASK-AUD-001` and `docs/tasks/MASTER_TASK_TRACKER.md` were updated to `IN_REVIEW` and then `COMPLETED` per owner-approved workflow)_

## Testing Requirements
Manual review; `git status` shows only docs/audit added. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
Implemented: Read-only inventory of the YOURGUILTY repository, existing frontend/backend status, development tools and runtimes, AGY MCP servers and agent skills, architectural gaps, and files to preserve; recorded findings in `docs/audit/REPO_STATE.md`.
Files changed:
- Added `docs/audit/REPO_STATE.md`
- Updated `docs/tasks/phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md` (`Status: COMPLETED`, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-AUD-001` status row → `COMPLETED`, Phase 00 Completed count → `1`)
Tests run:
- `git status` (post-edit verification) → only `docs/audit/REPO_STATE.md` (untracked), `TASK-AUD-001` (modified), `docs/tasks/MASTER_TASK_TRACKER.md` (modified), and pre-existing `tools/pixel-studio` (`package-lock.json` diff, untouched) present.
- Read-only CLI/runtime probes (`git`, `uv`, `uv` Python 3.12.13, `node`, `npm`, `pnpm`, `npx`, `docker`, `ollama`, `Get-ChildItem`, `Get-FileHash`) → verified installed vs unavailable/unconfigured tools without installing packages or models.
Acceptance criteria:
- [x] Report lists existing frontend code paths or states none exists (states no `frontend/` or `backend/` exists; distinguishes standalone `tools/pixel-studio` dev tool).
- [x] MCP/skills section distinguishes installed vs not installed (distinguishes session-loaded MCPs, on-disk `toolbox-postgres`, workspace/global/builtin skills, and absent MCPs).
- [ ] No files outside `docs/audit` changed — deliberately scoped exception approved by owner: `TASK-AUD-001` and canonical `docs/tasks/MASTER_TASK_TRACKER.md` updated to `IN_REVIEW` and then `COMPLETED` upon owner approval; no application/spec files modified, and `tools/pixel-studio` + root `MASTER_TASK_TRACKER.md` left untouched.
Deviations from spec:
- Updated `TASK-AUD-001` and `docs/tasks/MASTER_TASK_TRACKER.md` alongside `docs/audit/REPO_STATE.md` per `AGY_WORKFLOW.md` and owner approval.
- `docs/OPEN_SOURCE_REPOSITORIES.md`, `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`, and `docs/integration/EMR_COMPONENT_AUDIT.md` required no edits because their documented state matches the observed repository.
Open issues / follow-ups:
- Docker daemon running status (`docker info` blocked by `~/.docker/config.json` sandbox permission) and Ollama model availability (`127.0.0.1:11434` unreachable in sandbox) remain `UNVERIFIED` and should be checked in `TASK-AUD-002` after owner review.
- WindowsApps `python.exe`/`pip.exe` stubs fail on `PATH`; Phase 01+ should invoke `uv` / `.venv`.
- Root `README.md` and `MASTER_TASK_TRACKER.md` are unlinked duplicates of `docs/README.md` and `docs/tasks/MASTER_TASK_TRACKER.md`; root `MASTER_TASK_TRACKER.md` was left untouched (`NOT_STARTED`) pending owner confirmation on whether it should be removed or maintained as a mirror.
- `tools/pixel-studio` has no root `.gitmodules` entry and carries a pre-existing unstaged `package-lock.json` diff.
