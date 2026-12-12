# TASK-AUD-006: Dry-run AGY workflow on the documentation

Status: NOT_STARTED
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
- [ ] AGY lists the security invariants correctly
- [ ] AGY states it will implement one task at a time

## Testing Requirements
Owner review of the summary. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
