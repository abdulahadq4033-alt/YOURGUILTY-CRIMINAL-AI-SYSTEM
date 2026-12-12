# TASK-EMR-012: Adapt retrieval for case-level isolation

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Replace single-tenant retrieval assumptions with scoped indexes. REQUIRES EMR source.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md. This task requires the EMR repository path/source; if unavailable, set status BLOCKED and report.

## Dependencies
[TASK-EMR-011](../phase-04-rag/TASK-EMR-011-migrate-generic-document-ingestion-utilities.md), [TASK-RAG-003](../phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md)

## Implementation Steps
1. Port hybrid retrieval/rerank pieces behind interfaces
2. Inject scope into every call
3. Remove global caches

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/ (adapted)
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No global mutable index state
- [ ] Two cases never share results

## Testing Requirements
Isolation tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
