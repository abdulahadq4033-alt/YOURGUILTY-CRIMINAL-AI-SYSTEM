# RAG Architecture (`case_intelligence`)

Hybrid, permission-aware, multimodal, evidence-grounded RAG with reranking and claim-oriented retrieval. Reuses *concepts and selected components* from the EMR project (see integration/); nothing medical is carried over.

## Pipeline
```mermaid
flowchart LR
  Q[Agent query + intent] --> PS[PermissionService: allowed scopes/ids]
  PS --> QP[Query planner: rewrite, multi-query (bounded)]
  QP --> D[Dense: BGE-M3 vs Qdrant]
  QP --> S[Sparse/BM25]
  D --> F[RRF fusion]
  S --> F
  F --> R[Cross-encoder rerank BGE Reranker v2-M3]
  R --> PC[Post-check: row-level re-authorization]
  PC --> CA[Context assembly + neighbors]
  CA --> CV[Citation builder + verification]
  CV --> A[Agent]
```
**Permission step is first and last**: it fixes the searchable scope *before* any query is executed and re-validates every returned chunk.

## Index layout (Qdrant; scoping strategy `APPROVED` via ADR-021)
Collections by scope, not one global collection: `case_{case_id}__record` (admitted + record transcript), `case_{case_id}__private__{principal}` (per principal private/granted), `case_{case_id}__judge_review` (submitted pending review). When an item is disclosed/admitted, `ScopeManager.copy_on_disclosure(...)` **copies** its points into the target collection while keeping the source intact — the move is an auditable operation requiring an `IndexAuditSink`. A single shared collection with a mandatory `scope_key` filter was leak-tested and rejected as the sole boundary in TASK-RAG-003 (`ADR-021`). Dense vector: BGE-M3 (1024-d); sparse vector or separate BM25 for lexical (TASK-RAG-004).

## Retrieval policies per agent (`RetrievalPolicy`)
| Policy | Agents | Scope | Techniques |
|---|---|---|---|
| `controlled_record` | Judge | record + submitted + rules | hybrid, rerank, record-citation |
| `adversarial_heavy` | Prosecutor | granted+disclosed+record | hybrid, claim(support), temporal, multi-query |
| `adversarial_contradiction` | Defense | granted+disclosed+record | hybrid, claim(contradict), temporal, statement-compare |
| `investigation_full` | Detective | assigned material | all techniques incl. cross-modal; graph POST_MVP |
| `restricted_self` | Witness, Suspect | own sheet + own statements + disclosed readouts | hybrid over a tiny private index; no global search |
| `record_only` | Jurors | admitted + transcript | hybrid, rerank |

## What EMR provides vs. what is new
| Capability | EMR (as described by user; `UNVERIFIED` until audit) | YOURGUILTY work |
|---|---|---|
| PDF text, OCR, chunking, embeddings wrapper | exists (claimed) | adapt (page/timestamp locators, BGE-M3) |
| Hybrid + rerank + context assembly + citations | exists (claimed) | adapt; add RRF if absent, quote verification |
| Metadata filtering | exists (claimed) | not sufficient as security |
| Case isolation, agent ACLs, disclosure, admissibility, provenance, claim/temporal/contradiction retrieval, hidden-truth isolation, multimodal observations | **absent** | new |

## Retrieval result contract
```python
class RetrievedPassage(BaseModel):
    chunk_id: str; evidence_id: str; text: str; score: float
    locator: Locator                 # page | t_start/t_end | frame
    source_kind: Literal["original","derived"]; extractor: str | None; extractor_confidence: float | None
    citation: Citation               # verified (quote found in source)
```
Never returns counts of excluded results or reasons for exclusion.

Implemented in `backend/yourguilty/case_intelligence/schemas.py`: `Citation` enforces a non-blank quote of at most 200 characters; `RetrievedPassage` rejects a citation whose `evidence_id` differs from the passage; `export_json_schemas()` returns the versioned `1.0` contract bundle for `ChunkMeta`, `Locator`, `Citation`, and `RetrievedPassage`.

## Embedding service and index metadata (RAG-002)

`backend/yourguilty/case_intelligence/embed/` defines the dense-embedding boundary:

- `EmbeddingService.embed(texts, batch_size=None)` returns one vector per text in input order; `embed_query(text)` is the single-text convenience. Blank text, non-string items, wrong vector counts and wrong dimensions fail before a vector reaches an index.
- `BGEM3EmbeddingService` wraps BGE-M3 (1024-d, 8192-token maximum, 512-token default) behind a lazy optional import. Install with `uv pip install -e '.[embeddings]'`; a missing backend raises an actionable error. Sparse lexical weights and ColBERT vectors are deferred to the lexical-index task.
- Every collection records `EmbeddingIndexMetadata`: `model_id`, pinned `model_version`, `dimension`, `normalized`, `dtype`, `max_length` and schema `1.0`. `require_compatible()` raises on a dimension, model, version, normalization or schema mismatch, so an index is never written with a different vector space. Changing the embedder requires a re-index.
- `BGE_M3_AUDITED_REVISION` (`5617a9f6...`) is the snapshot audited on 2026-12-16. FlagEmbedding does not reliably forward `revision`, so pin the weights at deployment by pre-fetching that snapshot and passing its local path as `model_id`.
- Memory: AUD-002 measured a 4 GiB GPU. Load the embedder and reranker sequentially; `unload()` drops the model and clears the CUDA cache. Use fp16 on CUDA and fp32 on CPU.
- Determinism: CPU output is stable for the same model revision and input; GPU output is reproducible within floating-point tolerance, not guaranteed bit-identical. Tests use an injected deterministic backend. The service never logs or caches input text; callers authorize evidence first, and query results are never cached across principals.

## Scoped Qdrant index (RAG-003)

`backend/yourguilty/case_intelligence/index/` implements the per-scope Qdrant storage boundary (`ADR-021`):

- `ScopeKey` is the only way to address a collection (`record`, `judge_review`, or `private:<principal>`); raw collection names and raw filters are not exposed. Long IDs are compacted deterministically with a SHA-256 suffix within Qdrant's 255-character limit.
- Every collection stores `yourguilty` metadata (schema `1.0`, kind `evidence_chunks`, exact scope, and `EmbeddingIndexMetadata`) in Qdrant `config.metadata` (verified on Qdrant server `1.20.3`). Collections without a matching marker or with an incompatible embedder/dimension/distance are refused before reads, writes, or deletes.
- `QdrantIndex.search(...)` and `QdrantIndex.scroll(...)` short-circuit on empty `allowed_evidence_ids`, always build a mandatory `case_id` + `scope_key` + `evidence_id IN allowed` filter, and post-check every returned row against the scope, allowed IDs, deterministic UUIDv5 point ID, and finite score before surfacing it.
- `ScopeManager` requires an `IndexAuditSink` for `copy_on_disclosure`, `delete_scope`, and `remove_points`. It emits identifier-only `started`/`completed`/`failed` events (no evidence text or queries). A `started` sink failure blocks the mutation; repeated copy-on-disclosure calls are idempotent and preserve the source scope.
- Current limits (logged in `ARCHITECTURAL_DECISIONS.md`): evidence chunks only (record-transcript points without `evidence_id` defer to `RAG-005`), no durable production `IndexAuditSink` yet (`RAG-005`/Phase 07), and vector-duplication cost on disclosure must be measured in `RAG-019`.

## Scoped lexical index (RAG-004)

`backend/yourguilty/case_intelligence/index/lexical.py` adds BM25-style sparse lexical retrieval **inside the same per-scope Qdrant collections** (named sparse vector `lexical` with `models.Modifier.IDF`), keeping the dense vector unnamed for compatibility with `RAG-003` and avoiding duplicate collections:

- `tokenize_exact(text)` applies Unicode NFC + `.casefold()` and uses a single-pass alternation so compound courtroom identifiers (`21:30`, `09:15:00`, `P-4`, `D-12`, `FIR-104/2025`, `2026-12-16`, `s.302`, `IPC-302`) stay intact instead of splitting into noisy numeric fragments (e.g., querying `21:30` does not match `21:00` or `09:30`).
- `token_to_sparse_index(token)` maps tokens deterministically via BLAKE2b-32 (`yg-lex-v1:`) to uint32 indices; `encode_sparse_lexical(text)` uses sublinear TF (`1 + ln(tf)`) with sorted unique indices.
- `QdrantIndex.search_lexical(scope, query_text, allowed_evidence_ids, limit=10)` enforces the identical `ScopeKey`, empty-allowed short-circuit, `build_scope_filter`, and row-level post-checks as dense `search(...)`.
- `ScopeManager.copy_on_disclosure(...)` preserves both dense and lexical searchability while keeping the source scope intact.
- Legacy dense-only collections (`enable_lexical=False`) continue supporting dense search and raise `CollectionMetadataError` on `search_lexical`.

## Label-driven indexing pipeline (RAG-005)

`backend/yourguilty/case_intelligence/index/pipeline.py` (backed by `store/repositories/indexing.py`) connects persisted extracted chunks to the scoped Qdrant index:

- **Fail-closed label gate:** `IndexingPipeline.index_evidence(...)` validates every active chunk's `AccessLabel` before calling the embedder or writing to Qdrant. Missing, empty, malformed, or empty-`principals` labels raise `IndexingLabelError` with zero writes.
- **Active-generation filtering (`ING-006`) & annotations (`ING-015`):** `IndexingRepository` excludes superseded chunks (`supersedes_id`) when indexing, removes superseded point IDs on `reindex_evidence(...)`, and recomputes advisory `injection_suspect` annotations from chunk text into payload metadata.
- **Lifecycle transitions (all audited via `ScopeManager`):** `handle_grant` / `handle_disclosure` copy to `private:<principal>`; `handle_submission` copies to `judge_review`; `handle_admission` copies to `record` (items appear on the record only after admission); `handle_grant_revoked` deletes from `private:<principal>` without erasing `record`.
- **Audit sink & deferred scope:** `LoggingIndexAuditSink` emits identifier-only structured log records (no evidence text or queries). Derived observations (`obs_*`) defer to `TASK-RAG-015`, record-transcript points without `evidence_id` defer to `ORC-002`, and a durable DB audit table defers to Phase 07 (`GOV-*`).

## Hybrid retrieval with Reciprocal Rank Fusion (RAG-006)

`backend/yourguilty/case_intelligence/retrieval/hybrid.py` fuses dense and sparse lexical searches executed through `QdrantIndex`:

- `reciprocal_rank_fusion(dense_hits, lexical_hits, k=60, dense_weight=1.0, lexical_weight=1.0)` computes `Σ weight_i / (k + rank_i)` with 1-based ranks, ignores duplicate `chunk_id` entries within a single list, and tie-breaks deterministically by `(-score, chunk_id)`.
- `HybridRetriever.search(scope, query_text, allowed_evidence_ids, ...)` requires a typed `ScopeKey`, short-circuits to `[]` without embedding when `allowed_evidence_ids` is empty, runs both legs inside the same scoped collection, re-checks `case_id`/`scope_key`/`evidence_id` before fusion, and fails loudly (`CollectionMetadataError`) on legacy dense-only collections.
- Placed in the existing `case_intelligence/retrieval/` package (instead of creating a duplicate `retrieve/` package). No exclusion counts or reasons are returned.

## Cross-encoder reranker (RAG-007)

`backend/yourguilty/case_intelligence/retrieval/rerank.py` defines `Reranker`, `NoOpReranker`, and the lazy-loading `BGEReranker` (`BAAI/bge-reranker-v2-m3`, default `max_length=512`, `batch_size=16`):

- Disabled cleanly via `enabled=False` or `NoOpReranker`, and skipped automatically when `len(candidates) < min_candidates_to_rerank` (small corpora).
- Validates score counts and rejects non-numeric/non-finite scores; tie-breaks deterministically by `(-rerank_score, chunk_id)` and records wall-clock `latency_ms` in `RerankResult`.
- Follows `AUD-002` sequential GPU discipline: `unload()` / context-manager teardown drops the model and clears the CUDA cache; `use_fp16=True` is rejected on CPU.

## Permission-aware retrieval service (RAG-008)

`backend/yourguilty/case_intelligence/retrieval/service.py` is the **sole retrieval entry point** (`scope → hybrid search → post-check → optional rerank → post-check`):

- Resolves principal context and authorized `ScopeKey`s via `PermissionService.resolve_principal_context(...)` (`SPECTATOR`, unknown, cross-case, and empty-scope callers return an identical empty `RetrievalResponse` with zero embedder/Qdrant calls, `INV-11`).
- Re-authorizes every chunk via `PermissionService.can_read_chunk(...)` **before** reranking (so unauthorized text never reaches the reranker) and **after** reranking (guarding mid-flight revocation). Drops happen silently with zero exclusion counts or reasons.
- Enforced structurally by the `agents-no-direct-index` contract in `backend/.importlinter` (`yourguilty.agents` cannot import `yourguilty.case_intelligence.index` or `qdrant_client`).

## Temporal retrieval (RAG-010)

`backend/yourguilty/case_intelligence/retrieval/temporal.py` wraps `PermissionAwareRetrievalService` with time-window filtering, deterministic boosting, and clock-offset correction via `provenance/time.py` (`ING-008`):

- `TimeWindow` accepts `[start, end]` or `target ± tolerance_seconds` (timezone-aware), `include_displayed`, `min_confidence`, `match_time_of_day`, and `boost_weight`.
- Reuses `TimeModelBundle` (`time_model_from_storage` + `resolve_time_correction`) when present in payload metadata, falling back to `extract_times(..., default_tz="UTC")`.
- Always returns `displayed_time` and `corrected_time` side by side (`displayed = true + offset_seconds`), never overwriting displayed readings and never leaking unauthorized rows or exclusion counts.

## Claim-oriented retrieval (RAG-012)

`backend/yourguilty/case_intelligence/retrieval/claim.py` drives `support`, `contradict`, and `contextualize` retrieval relative to a structured `ClaimQuery`:

- `expand_claim_queries(claim)` performs bounded deterministic expansion (≤4 queries) with entity, location, negation, and time anchors.
- Delegates exclusively to `PermissionAwareRetrievalService` (and optionally `TemporalRetriever` for `time_ref` windows). When `claim.claim_id` is provided with a wired `ClaimLedgerService`, hidden/missing claims short-circuit immediately to empty (`INV-11`).
- Annotates each authorized passage with an advisory `relation_hint` (`supports_hint`, `contradicts_hint`, or `context_hint`) and deterministic signals — never a final verdict or judgment.

## Context assembly, citations and quote verification (RAG-013)

`backend/yourguilty/case_intelligence/context/` builds prompt-ready evidence bundles with verified citations:

- `citations.py`: `verify_quote_in_source(...)` checks exact match, normalized match (typography, dashes, hyphenated line breaks, whitespace), and optional OCR-tolerant fuzzy window matching (`0/o`, `1/l/|`, `rn/m`, `vv/w`, default threshold `0.88`). Fabricated quotes fail verification; `build_citation(...)` enforces `≤200` chars (`schemas.Citation`).
- `assemble.py`: `assemble_context(...)` re-authorizes both primary hits and expanded chunk neighbors (`load_chunk_neighbors` + `PermissionService.can_read_chunk`), prefixes headers flagging `derived` passages with extractor confidence, recomputes `injection_suspect` annotations, wraps content in `<evidence_passage>` delimiters (`INV-10`), and enforces a deterministic `token_budget`.

## Agent retrieval policies (RAG-014)

`backend/yourguilty/case_intelligence/policies.py` binds all six canonical policies (`controlled_record`, `adversarial_heavy`, `adversarial_contradiction`, `investigation_full`, `restricted_self`, `record_only`) via `RetrievalPolicyRegistry` and `PolicyEnforcedRetriever`:

- **Judge (`controlled_record`):** `record` + `judge_review` only — private scopes are explicitly blocked.
- **Witness / Suspect (`restricted_self`):** own `private:<principal>` scope only — no `record`, no `judge_review`, no case-wide search, tight budget (`top_k=4`, `token_budget=800`, rerank/claim/temporal disabled).
- **Juror (`record_only`):** admitted `record` only.
- Role-policy mismatches and disallowed techniques raise `PolicyViolationError`. `RetrievalPolicyRegistry.export_config()` emits a deterministic snapshot ready for `AgentPolicyRegistry` once Phase 07 (`GOV-003`) is implemented.
