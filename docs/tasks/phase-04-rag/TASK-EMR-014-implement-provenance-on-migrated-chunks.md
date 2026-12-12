# TASK-EMR-014: Implement provenance on migrated chunks

Status: NOT_STARTED
Priority: MEDIUM
Phase: 4
Scope: MVP
Estimated Complexity: SMALL

## Objective
Attach locator, extractor version, time sets to migrated chunk outputs.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-EMR-011](../phase-04-rag/TASK-EMR-011-migrate-generic-document-ingestion-utilities.md), [TASK-ING-009](../phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md)

## Implementation Steps
1. Map EMR citation metadata to Locator/Provenance
2. Backfill extractor versions
3. Verify quote check

## Expected Files / Modules
backend/yourguilty/case_intelligence/provenance/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] All chunks have provenance fields
- [ ] Citations verify

## Testing Requirements
Provenance tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
