# TASK-RAG-007: Cross-encoder reranker integration

Status: COMPLETED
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
- [x] Rerank changes order measurably on test set
- [x] Latency recorded

## Testing Requirements
Tests with mocked scores + benchmark script. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Cross-encoder reranker interface (`Reranker`), `NoOpReranker`, and lazy-loading `BGEReranker` adapter for `BAAI/bge-reranker-v2-m3` in `backend/yourguilty/case_intelligence/retrieval/rerank.py` (reusing the existing `retrieval/` package).

Modules added / changed:
- Added `backend/yourguilty/case_intelligence/retrieval/rerank.py` — `Reranker`, `NoOpReranker`, `BGEReranker`, `RerankedHit`, `RerankResult`, typed errors (`RerankError`, `RerankConfigurationError`, `RerankBackendUnavailableError`, `RerankBackendError`), batching (`batch_size=16`), device resolution (`auto`/`cpu`/`cuda`), fp16-on-CUDA / fp32-on-CPU enforcement, `enabled` and `min_candidates_to_rerank` skip gates, strict score validation (count, numeric, finite), deterministic `(-rerank_score, chunk_id)` tie-breaking, `latency_ms` measurement via `time.perf_counter()`, and `unload()` / context-manager CUDA cleanup per `AUD-002`.
- Updated `backend/yourguilty/case_intelligence/retrieval/__init__.py` — exported reranker public symbols.
- Added `backend/tests/test_rag_rerank.py` — 12 tests covering measurable reordering, batching split, latency recording, deterministic tie-breaking, `enabled=False` and small-corpus skip without loading model, `NoOpReranker`, malformed score rejection, CPU fp16 guard, blank query error, `unload()` cleanup, and missing `FlagEmbedding` actionable error.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check yourguilty/case_intelligence/retrieval tests/test_rag_rerank.py` → clean after adding `# noqa: B027` on optional `Reranker.unload`.
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 114 files, 471 dependencies. Contracts: 6 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q tests/test_rag_rerank.py tests/test_rag_hybrid.py` → `27 passed in 3.05s` (12 rerank + 15 hybrid tests).

Acceptance criteria:
- [x] Rerank changes order measurably on test set (`test_reranker_reorders_candidates_and_records_latency`: reorders `[chk_1, chk_2, chk_3]` to `[chk_2, chk_3]` using cross-encoder scores).
- [x] Latency recorded (`RerankResult.latency_ms` measured with `time.perf_counter()` on both applied and skipped/noop paths).

Deviations from spec:
- Implemented in `backend/yourguilty/case_intelligence/retrieval/rerank.py` rather than creating a duplicate `retrieve/` folder.
- Real BGE Reranker v2-M3 weight loading/benchmark remains `UNVERIFIED` because `torch`/`FlagEmbedding` are not installed and ~2.3 GB of weights are not cached (`AUD-002` documents the deferred measurement commands).

Open issues / follow-ups:
- `TASK-RAG-007` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Integrated optionally inside `TASK-RAG-008` (`RetrievalService`).
