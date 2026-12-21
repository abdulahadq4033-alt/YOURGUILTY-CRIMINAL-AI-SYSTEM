# TASK-RAG-019: RAG evaluation tests on the golden case

Status: COMPLETED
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
- [x] Permission precision = 100%
- [x] Metrics table committed

## Testing Requirements
Evaluation scripts in CI nightly/manual. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Built the golden-case RAG evaluation harness over `cases/golden_001/` exercising the real `IndexingPipeline`, `ScopeManager`, `QdrantIndex` sparse lexical retrieval, `HybridRetriever`, `BGEReranker` wrapper, and `PermissionAwareRetrievalService`, and committed the measured metrics table to `docs/evaluation/RAG_RESULTS.md`.

- **Files changed:**
  - `backend/tests/rag/test_golden_case_eval.py`: Indexes all 10 `golden_001` evidence items into in-memory Qdrant using real `AccessLabel` routing and `EvidenceGrantRow` grants; runs 8 labeled queries (7 positive + 1 unauthorized defense probe) plus a spectator check across 4 modes (`dense_only_bow`, `lexical_sparse`, `hybrid_rrf_k60`, `hybrid_rrf_k60_rerank`) and an RRF `k` sweep (`10, 30, 60, 100`).
  - `docs/evaluation/RAG_RESULTS.md`: Recorded exact measured table (100% permission precision across every mode & `k` value) with explicit `UNVERIFIED` disclaimer for neural `BAAI/bge-m3` scores.
- **Verification:**
  - `uv --directory backend run --no-sync pytest -s -q --tb=short tests/rag/test_golden_case_eval.py` → `1 passed in 3.27s` (`permission_precision = 1.0` across all 4 modes and `k in (10, 30, 60, 100)`).
- **Deviations:** Because `FlagEmbedding`/`torch` are not installed locally, the dense leg uses a deterministic 64-d hashed BoW stand-in and reranking uses a deterministic token-overlap stand-in; documented explicitly in `docs/evaluation/RAG_RESULTS.md`.
- **Open issues:** Re-run with real `BAAI/bge-m3` embeddings/reranker and larger multi-chunk corpus when GPU deps are available.
