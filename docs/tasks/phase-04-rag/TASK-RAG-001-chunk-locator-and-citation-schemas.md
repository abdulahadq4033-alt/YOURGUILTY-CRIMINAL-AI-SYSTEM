# TASK-RAG-001: Chunk, locator and citation schemas

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: SMALL

## Objective
Finalize ChunkMeta, Locator, Citation, RetrievedPassage models.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md), [TASK-ING-006](../phase-03-evidence-ingestion/TASK-ING-006-normalization-and-structure-aware-chunking.md)

## Implementation Steps
1. Implement per RAG docs
2. Add JSON schema export
3. Version the schema

## Expected Files / Modules
backend/yourguilty/case_intelligence/schemas.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Schemas match docs
- [ ] Locator supports page, time range, frame

## Testing Requirements
Serialization tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
