# TASK-RAG-019: RAG evaluation tests on the golden case

Status: NOT_STARTED
Priority: MEDIUM
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Labeled queries and claims with metrics and ablations.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-014](../phase-04-rag/TASK-RAG-014-agent-retrieval-policies.md), [TASK-TRU-007](../phase-05-truth-engine/TASK-TRU-007-golden-case-validation-and-publication-end-to-end.md)

## Implementation Steps
1. Build query/claim label set
2. Run dense/BM25/hybrid/+rerank
3. Record metrics and RRF k sweep

## Expected Files / Modules
backend/tests/rag/, docs/evaluation/RAG_RESULTS.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Permission precision = 100%
- [ ] Metrics table committed

## Testing Requirements
Evaluation scripts in CI nightly/manual. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
