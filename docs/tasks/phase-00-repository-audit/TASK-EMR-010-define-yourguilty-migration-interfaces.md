# TASK-EMR-010: Define YOURGUILTY migration interfaces

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Specify Protocol/ABC signatures (parser, OCR, chunker, embedder, index, reranker, assembler, verifier) as a design document.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-EMR-009](../phase-00-repository-audit/TASK-EMR-009-define-reusable-module-boundaries.md)

## Implementation Steps
1. Write signatures and data types
2. Specify error behavior and scope arguments
3. Review with owner

## Expected Files / Modules
docs/integration/RAG_COMPONENT_MIGRATION.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Interfaces carry scope/principal parameters where needed
- [ ] Owner approval recorded

## Testing Requirements
n/a (design). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
