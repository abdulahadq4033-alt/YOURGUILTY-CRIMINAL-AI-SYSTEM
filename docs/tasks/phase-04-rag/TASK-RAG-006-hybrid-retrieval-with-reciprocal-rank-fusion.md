# TASK-RAG-006: Hybrid retrieval with Reciprocal Rank Fusion

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Combine dense and sparse results.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-005](../phase-04-rag/TASK-RAG-005-indexing-pipeline-driven-by-label-events.md)

## Implementation Steps
1. Run both searches
2. Implement RRF with configurable k
3. Deduplicate

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/hybrid.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] RRF unit-tested against hand-computed ranks
- [ ] Hybrid beats single-mode on golden queries or documented otherwise

## Testing Requirements
RRF tests; retrieval metric smoke test. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
