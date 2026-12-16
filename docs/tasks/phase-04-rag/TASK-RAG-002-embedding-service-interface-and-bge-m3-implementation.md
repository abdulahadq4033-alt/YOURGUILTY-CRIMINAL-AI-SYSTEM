# TASK-RAG-002: Embedding service interface and BGE-M3 implementation

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Embedder behind an interface with batching and device selection.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-AUD-002](../phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md), [TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Define EmbeddingService
2. Implement BGE-M3 (dense; sparse optional)
3. Record model version and dimension in index metadata

## Expected Files / Modules
backend/yourguilty/case_intelligence/embed/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Embeddings deterministic for same input
- [x] Dimension recorded; mismatch raises

## Testing Requirements
Unit tests with small model or mock. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report

Implemented the RAG-002 embedding boundary in `backend/yourguilty/case_intelligence/embed/` with five modules:

- `errors.py` — typed failures for configuration, input, backend output, dimension mismatch, metadata mismatch and a missing optional backend.
- `metadata.py` — immutable `EmbeddingIndexMetadata` (`model_id`, `model_version`, `dimension`, `normalized`, `dtype`, `max_length`, schema `1.0`) plus `require_compatible()`, which raises on a dimension, model, version, normalization or schema mismatch so an index is never written with a different vector space.
- `service.py` — the `EmbeddingService` ABC. `embed(texts, batch_size=None)` validates a sequence of non-blank strings, preserves input order, rejects a wrong vector count, rejects non-numeric and non-finite values, enforces the declared dimension, and unit-normalizes with `math.fsum`. `embed_query(text)` is the single-text convenience; an empty sequence is a no-op that does not load the backend.
- `bge_m3.py` — `BGEM3EmbeddingService` with a lazy `FlagEmbedding` import, `auto`/`cpu`/`cuda` device resolution, fp16 default on CUDA and fp32 on CPU, configurable `max_length` (default 512, hard maximum 8192), a thread-safe one-time load, and `unload()`/context-manager cleanup that drops the model, runs `gc.collect()` and clears the CUDA cache. Only dense vectors are requested (`return_dense=True`, `return_sparse=False`, `return_colbert_vecs=False`).
- `__init__.py` — public exports and constants.

`backend/pyproject.toml` gains an optional `embeddings = ["FlagEmbedding>=1.4.2"]` extra so the core install and unit tests stay free of torch. `backend/tests/test_rag_embedding.py` adds 19 contract tests using an injected deterministic fake `BGEM3FlagModel`; no real model or weight download is required.

Facts verified while implementing: FlagEmbedding `1.4.2` is the current release; `BGEM3FlagModel` accepts `devices`, `use_fp16`, `normalize_embeddings`, `batch_size`, `passage_max_length` and `encode(...)["dense_vecs"]`. The audited BGE-M3 snapshot is `5617a9f61b028005a4858fdac845db406aefb181` (2024-07-03, MIT, XLM-RoBERTa-large, 1024-d, 8192 tokens). FlagEmbedding does not reliably forward a `revision` argument to its loader, so the constant is recorded as `model_version` and deployment must pin weights by pre-fetching that snapshot and passing the local path as `model_id`.

Docs: `docs/rag/RAG_ARCHITECTURE.md` documents the interface, metadata contract, audited revision, sequential loading and determinism limits; `docs/rag/RETRIEVAL_PIPELINE.md` adds the pre-write metadata compatibility check and the unload-between-stages rule.

Tests and checks (run from `backend/`): targeted `pytest tests/test_rag_embedding.py -q` → **19 passed**; full suite `pytest -q` → **347 passed, 4 skipped, 1 warning** (pre-existing Starlette/httpx deprecation); `ruff check yourguilty/case_intelligence/embed tests/test_rag_embedding.py` → clean; `lint-imports` → **6 kept, 0 broken**, including the Hidden Truth and domain-purity contracts.

Determinism: CPU output is stable for the same model revision and input; GPU output is reproducible within floating-point tolerance, not guaranteed bit-identical. Tests prove the service contract is deterministic through the fake backend.

Deviations: real BGE-M3 loading, peak memory and throughput remain `UNVERIFIED` because torch/FlagEmbedding are not installed and ~2.3 GB of weights are not cached; installing them would exceed this task's scope, and AUD-002 recorded the deferred measurement commands. Sparse lexical weights and ColBERT vectors are deferred to the lexical-index task. No application code logs, caches or persists input text, and no security invariant or import boundary changed.

Open issues: none new. The existing AUD-002 findings still apply — BGE-M3 and the reranker must load sequentially on the 4 GiB GPU, and a clean boot is needed before real throughput measurement.
