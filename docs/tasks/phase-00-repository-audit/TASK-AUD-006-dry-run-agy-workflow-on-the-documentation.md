# TASK-AUD-006: Dry-run AGY workflow on the documentation

Status: COMPLETED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Confirm AGY reads AGENTS.md and the docs in the required order and reports its understanding without coding.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. AGY reads AGENTS.md and docs/README.md, MASTER_ARCHITECTURE.md
2. AGY summarizes invariants and the task workflow
3. Owner corrects misunderstandings by editing docs

## Expected Files / Modules
docs/audit/AGY_DRYRUN.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] AGY lists the security invariants correctly
- [x] AGY states it will implement one task at a time

## Testing Requirements
Owner review of the summary. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
Implemented: Executed the documentation-first AGY workflow dry-run without writing application code or installing dependencies; created `docs/audit/AGY_DRYRUN.md` summarizing all 13 security invariants (`INV-01`..`INV-13`), module boundary rules, verified vs. unverified/unresolved audit findings, one-task-at-a-time workflow discipline, and a dry-run walkthrough for `TASK-FND-001`.
Files changed:
- Added `docs/audit/AGY_DRYRUN.md`
- Updated `docs/tasks/phase-00-repository-audit/TASK-AUD-006-dry-run-agy-workflow-on-the-documentation.md` (`Status: COMPLETED`, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-AUD-006` status row → `COMPLETED`, Phase 00 Completed count → `2`)
Tests run:
- Manual review & `git status --short` / `git diff docs/tasks/` → verified only `docs/audit/AGY_DRYRUN.md`, `TASK-AUD-006`, and `docs/tasks/MASTER_TASK_TRACKER.md` changed (plus untouched pre-existing `tools/pixel-studio` diff); no application files created or dependencies installed.
Acceptance criteria:
- [x] AGY lists the security invariants correctly (`INV-01`..`INV-13` and `AGENTS.md` invariants listed in `docs/audit/AGY_DRYRUN.md` §2).
- [x] AGY states it will implement one task at a time (documented in `docs/audit/AGY_DRYRUN.md` §3 and enforced before `TASK-FND-001`).
Deviations from spec:
- Prompt referenced `docs/architecture/MASTER_ARCHITECTURE.md`; actual canonical file is `docs/MASTER_ARCHITECTURE.md` (recorded in `docs/audit/AGY_DRYRUN.md` §1).
- `docs/OPEN_SOURCE_REPOSITORIES.md`, `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`, and `docs/integration/EMR_COMPONENT_AUDIT.md` required no edits because no behavior differed from spec.
Open issues / follow-ups:
- Owner approved `TASK-AUD-006` completion and `TASK-FND-001` implementation start.
