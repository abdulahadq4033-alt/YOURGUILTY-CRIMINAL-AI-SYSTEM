# TASK-AUD-003: Verify licenses, versions and install needs of listed repositories

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Replace UNVERIFIED entries in OPEN_SOURCE_REPOSITORIES.md with checked facts for repos adopted in the MVP.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. For each repo check LICENSE, latest release, install method, dependencies from official docs
2. Check model-weight licenses for BGE-M3 and BGE Reranker v2-M3
3. Update the table; keep UNVERIFIED where checks fail

## Expected Files / Modules
docs/OPEN_SOURCE_REPOSITORIES.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Each MVP repo has license, version checked date, install requirement
- [ ] No fabricated values; unknowns remain UNVERIFIED
- [ ] Commercial-use notes cite the license text

## Testing Requirements
Reviewer spot-checks 3 entries against source. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
