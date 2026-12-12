# TASK-RAG-018: Legal knowledge ingestion (filtered Open India Law subset)

Status: NOT_STARTED
Priority: LOW
Phase: 4
Scope: POST_MVP
Estimated Complexity: LARGE

## Objective
Ingest a small, filtered criminal-law subset into legal_* collections.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-005](../phase-04-rag/TASK-RAG-005-indexing-pipeline-driven-by-label-events.md), [TASK-AUD-004](../phase-00-repository-audit/TASK-AUD-004-verify-dataset-access-and-schemas-no-bulk-download.md)

## Implementation Steps
1. Define filters (act ids, in_force, court subset)
2. Stream parquet shards; never download all
3. Re-embed with BGE-M3; attribute CC-BY-4.0

## Expected Files / Modules
backend/yourguilty/case_intelligence/legal/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Corpus size and filter documented
- [ ] Attribution present
- [ ] Separate collections from case evidence

## Testing Requirements
Retrieval sanity tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
