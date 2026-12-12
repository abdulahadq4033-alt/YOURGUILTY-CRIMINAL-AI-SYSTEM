# TASK-EMR-001: Locate and inspect the EMR repository

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Obtain read-only access to the EMR project and record its structure. REQUIRES the EMR repository path from the owner; if absent, mark BLOCKED.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. Ask the owner for the repository path
2. Create a read-only copy or open in place without edits
3. Record tree, dependencies, tests, git summary in EMR_COMPONENT_AUDIT.md

## Expected Files / Modules
docs/integration/EMR_COMPONENT_AUDIT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Repository path recorded or task marked BLOCKED
- [ ] No EMR file modified (verified via git status in EMR repo)

## Testing Requirements
git status clean in EMR repo. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
