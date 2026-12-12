# TASK-RAG-015: Cross-modal retrieval over observations

Status: NOT_STARTED
Priority: MEDIUM
Phase: 4
Scope: POST_MVP
Estimated Complexity: MEDIUM

## Objective
Text queries retrieve transcript/caption/OCR observations with media locators.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md), [TASK-ING-009](../phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md)

## Implementation Steps
1. Index observation chunks
2. Return locators and extractor confidence
3. Merge modalities in fusion

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/crossmodal.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Query for a described action returns correct timestamp range on fixture

## Testing Requirements
Fixture-based tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
