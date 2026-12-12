# TASK-RAG-007: Cross-encoder reranker integration

Status: NOT_STARTED
Priority: MEDIUM
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Rerank top-N with BGE Reranker v2-M3; allow disabling.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-AUD-002](../phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md), [TASK-RAG-006](../phase-04-rag/TASK-RAG-006-hybrid-retrieval-with-reciprocal-rank-fusion.md)

## Implementation Steps
1. Implement Reranker interface
2. Batch and device handling
3. Config to skip for small corpora

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/rerank.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Rerank changes order measurably on test set
- [ ] Latency recorded

## Testing Requirements
Tests with mocked scores + benchmark script. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
