# TASK-RAG-006: Hybrid retrieval with Reciprocal Rank Fusion

Status: IN_REVIEW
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
- [x] RRF unit-tested against hand-computed ranks
- [x] Hybrid beats single-mode on golden queries or documented otherwise

## Testing Requirements
RRF tests; retrieval metric smoke test. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Deterministic Reciprocal Rank Fusion (`reciprocal_rank_fusion`) and scoped hybrid retrieval (`HybridRetriever`) in `backend/yourguilty/case_intelligence/retrieval/hybrid.py` (reusing the existing `retrieval/` package instead of duplicating `retrieve/`).

Modules added / changed:
- Added `backend/yourguilty/case_intelligence/retrieval/hybrid.py` — `DEFAULT_RRF_K = 60`, `DEFAULT_TOP_K = 8`, `DEFAULT_CANDIDATE_LIMIT = 50`, `FusedHit`, `reciprocal_rank_fusion()` (1-based ranks, configurable `k` and non-negative finite weights, per-list `chunk_id` deduplication, deterministic `(-score, chunk_id)` tie-break), and `HybridRetriever` (validates embedder-index compatibility, short-circuits on empty `allowed_evidence_ids` before embedding, executes both dense and lexical legs on the same `ScopeKey`, performs belt-and-suspenders authorization check prior to fusion, propagates `CollectionMetadataError` on legacy dense-only collections).
- Updated `backend/yourguilty/case_intelligence/retrieval/__init__.py` — exported public hybrid symbols.
- Added `backend/tests/test_rag_hybrid.py` — 15 tests covering hand-computed RRF scores, custom `k`/weights/deduplication, deterministic tie-breaking, invalid parameter validation, API scoping signature, empty-allowed short-circuit without embedding, missing embedder/vector error, two-principal canary isolation, MRR@1 smoke test on mixed semantic + exact-code courtroom queries (hybrid `1.0` > dense-only and lexical-only), and legacy dense-only error propagation.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 113 files, 457 dependencies. Contracts: 6 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `486 passed, 4 skipped, 1 warning in 41.31s` (4 skips are opt-in live Postgres tests when `RUN_POSTGRES_PRIVILEGE_TESTS=1` is unset)
- Live Qdrant `v1.20.3` hybrid RRF smoke test (`http://127.0.0.1:6333`, `create_payload_indexes=True`, `chk_1` promoted to `#1` via `dense_rank=2, lexical_rank=1`, `ev_3` excluded, empty-allowed short-circuit, cleanup) → `LIVE_HYBRID_SMOKE=OK`, `LEFTOVERS= []` (exit 0)

Acceptance criteria:
- [x] RRF unit-tested against hand-computed ranks (`test_rrf_matches_hand_computed_ranks`, `test_rrf_custom_k_weights_and_deduplication`, `test_rrf_tie_breaks_deterministically_by_chunk_id`).
- [x] Hybrid beats single-mode on golden queries or documented otherwise (`test_hybrid_beats_single_mode_on_golden_queries`: hybrid MRR = `1.0`, strictly exceeding both dense-only and lexical-only on the mixed semantic + exact-token courtroom query fixture). Full golden-case evaluation remains in `TASK-RAG-019`.

Deviations from spec:
- Implemented in the existing `backend/yourguilty/case_intelligence/retrieval/hybrid.py` package rather than creating a duplicate `retrieve/` folder.

Open issues / follow-ups:
- `TASK-RAG-006` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Once `COMPLETED`, `TASK-RAG-007` (*Cross-encoder reranker integration*) and `TASK-RAG-008` (*Permission-aware retrieval service*) are unblocked.
