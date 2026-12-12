# TASK-EMR-008: Identify medical-specific dependencies

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
List everything medical in prompts, schemas, vocab, defaults and permissions. REQUIRES EMR source.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md. This task requires the EMR repository path/source; if unavailable, set status BLOCKED and report.

## Dependencies
[TASK-EMR-002](../phase-00-repository-audit/TASK-EMR-002-audit-the-existing-rag-pipeline-end-to-end.md), [TASK-EMR-003](../phase-00-repository-audit/TASK-EMR-003-identify-reusable-document-processing-modules.md), [TASK-EMR-004](../phase-00-repository-audit/TASK-EMR-004-audit-embedding-implementation.md), [TASK-EMR-005](../phase-00-repository-audit/TASK-EMR-005-audit-hybrid-retrieval-and-bm25.md), [TASK-EMR-006](../phase-00-repository-audit/TASK-EMR-006-audit-reranking-implementation.md), [TASK-EMR-007](../phase-00-repository-audit/TASK-EMR-007-audit-context-assembly-and-citations.md)

## Implementation Steps
1. Search code for medical terms/entities
2. Mark each as drop/replace
3. Update audit table categories

## Expected Files / Modules
docs/integration/EMR_COMPONENT_AUDIT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Complete list of medical coupling points with locations

## Testing Requirements
n/a (audit). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
