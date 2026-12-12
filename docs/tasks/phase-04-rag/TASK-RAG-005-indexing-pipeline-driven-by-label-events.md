# TASK-RAG-005: Indexing pipeline driven by label events

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Embed and index chunks into the right scope; move/copy on disclosure/admission.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-002](../phase-04-rag/TASK-RAG-002-embedding-service-interface-and-bge-m3-implementation.md), [TASK-RAG-003](../phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md), [TASK-RAG-004](../phase-04-rag/TASK-RAG-004-scoped-lexical-index-bm25-or-qdrant-sparse.md), [TASK-ING-009](../phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md)

## Implementation Steps
1. Index after label assignment only
2. Handle grant/disclosure/admission events
3. Reindex on extractor version change

## Expected Files / Modules
backend/yourguilty/case_intelligence/index/pipeline.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] A newly admitted item appears in record scope only after the event
- [ ] Never indexed before label exists

## Testing Requirements
Workflow tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
