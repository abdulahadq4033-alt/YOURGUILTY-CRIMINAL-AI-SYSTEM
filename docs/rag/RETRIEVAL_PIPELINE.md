# Retrieval Pipeline

## API
```python
class RetrievalRequest(BaseModel):
    principal_id: str; trial_id: str | None; case_id: str
    query: str; intent: Literal["general","support","contradict","contextualize","timeline","statement_compare"] = "general"
    claim: ClaimQuery | None = None
    time_window: TimeWindow | None = None; media_filter: list[str] | None = None
    budget: RetrievalBudget = RetrievalBudget(max_rounds=3, top_k=8)
def retrieve(req) -> RetrievalResponse
```

## Steps
1. **Scope**: `PermissionService.allowed_evidence_ids(principal, trial, purpose)` → scope keys; if empty → empty response (no hint).
2. **Query planning (bounded)**: one planner call at most: rewrite into ≤4 queries (vague "Is the witness lying?" → statements by witness, timeline records, location evidence, corroboration). Deterministic fallback = original query.
3. **Dense search** (BGE-M3) and **sparse/BM25** per query within scope; filter `evidence_id ∈ allowed` injected server-side.
4. **Fusion**: Reciprocal Rank Fusion, `score = Σ 1/(k + rank_i)` with k=60 (default `UNVERIFIED`, tune on golden case); dedupe by chunk_id.
5. **Rerank**: cross-encoder (BGE Reranker v2-M3) on top 50 → top_k. Skippable by config for small corpora.
6. **Post-check**: re-authorize each chunk via PermissionService; drop silently.
7. **Context assembly**: expand with neighbor chunks and document header (contextual retrieval: prepend `[doc title | source type | page/time | owner label-safe]`), merge adjacent passages, de-duplicate, token budget.
8. **Citations**: build `Citation(evidence_id, locator, quote≤200 chars)`; verify quote ∈ source text; derived items marked with extractor confidence.

**Embedding metadata (RAG-002):** dense vectors come from `EmbeddingService.embed(...)`. Before writing, compare the collection's `EmbeddingIndexMetadata` (`model_id`, pinned `model_version`, `dimension`, `normalized`, schema) with the service metadata; `require_compatible()` raises and blocks the write on any mismatch. A model change requires a full re-index. On the 4 GiB GPU, load the embedder and reranker sequentially and call `unload()` between stages (AUD-002).

**Scoped index (RAG-003):** dense reads and writes go through `QdrantIndex` using a typed `ScopeKey` (`record`, `judge_review`, or `private:<principal>`) with no raw collection-name or raw-filter API (`ADR-021`). Empty `allowed_evidence_ids` short-circuits immediately; non-empty reads enforce a server-built `case_id` + `scope_key` + `evidence_id IN allowed` filter plus row-level post-checks. Disclosure copies move points via `ScopeManager.copy_on_disclosure(...)` with required identifier-only audit events (`IndexAuditSink`).

**Scoped lexical index (RAG-004):** lexical search shares the same per-scope Qdrant collection via named sparse vector `lexical` (`Modifier.IDF`) and a deterministic exact-token encoder (`lexical.py`). Compound tokens (`21:30`, `P-4`, `FIR-104/2025`, `2026-12-16`, `s.302`) stay intact. `QdrantIndex.search_lexical(...)` reuses the exact same `ScopeKey`, mandatory filter, empty-allowed short-circuit, and post-check pipeline as dense search.

**Label-driven indexing (RAG-005):** `IndexingPipeline` never embeds or writes a chunk until a valid `AccessLabel` exists (`IndexingLabelError` otherwise). Only active unsuperseded chunks are indexed, `injection_suspect` annotations are recomputed, and grant/disclosure/submission/admission/revocation transitions delegate to `ScopeManager` with required `IndexAuditSink` records.

**Hybrid RRF fusion (RAG-006):** `HybridRetriever.search(...)` runs both `QdrantIndex.search(...)` and `QdrantIndex.search_lexical(...)` over the same `ScopeKey` and fuses them via `reciprocal_rank_fusion(..., k=60)` with per-list deduplication and deterministic `(-score, chunk_id)` tie-breaking. Empty `allowed_evidence_ids` short-circuits before calling the embedder.

**Cross-encoder reranking (RAG-007):** `BGEReranker` wraps `BAAI/bge-reranker-v2-m3` behind `Reranker` with lazy `FlagEmbedding` loading, batching, `enabled=False` / small-corpus skip (`min_candidates_to_rerank`), `latency_ms` tracking, and `unload()` CUDA cleanup for the 4 GiB dev GPU (`AUD-002`).

**Permission-aware entry point (RAG-008):** `PermissionAwareRetrievalService.retrieve(...)` enforces the full `scope → hybrid search → can_read_chunk → optional rerank → can_read_chunk` pipeline. Unauthorized/empty callers receive an identical empty `RetrievalResponse` with no exclusion counts or reasons (`INV-01`, `INV-02`, `INV-11`). Agents are barred from importing `case_intelligence.index` or `qdrant_client` by `backend/.importlinter`.

**Temporal retrieval (RAG-010):** `TemporalRetriever.retrieve(...)` delegates solely to `PermissionAwareRetrievalService`, evaluates `TimeWindow` against `TimeModelBundle` (or extracted text timestamps) using `ING-008` clock-offset hypotheses (`resolve_time_correction`), boosts matched hits deterministically, and returns `displayed_time` and `corrected_time` side by side.

**Claim-oriented retrieval (RAG-012):** `ClaimRetriever.retrieve(...)` executes bounded deterministic expansion (≤4 queries) through `PermissionAwareRetrievalService` (plus optional `TemporalRetriever` for `time_ref`), checks stored claim visibility via `ClaimLedgerService` when `claim_id` is set, and attaches advisory `relation_hint` signals (`supports_hint` / `contradicts_hint` / `context_hint`, never verdicts).

**Context assembly & citations (RAG-013):** `assemble_context(...)` re-authorizes hits and expanded neighbors (`can_read_chunk`), builds verified ≤200-char `Citation`s (`verify_quote_in_source` with exact, normalized, and optional OCR-tolerant matching), flags derived passages with extractor confidence in the contextual header, wraps bodies in `<evidence_passage>` delimiters (`INV-10`), and enforces `token_budget`.

## Specialized retrieval
- **Claim-oriented**: `ClaimQuery{claim_id, text, type, entities, time_ref, intent}`. Intent `support` retrieves passages entailing/aligned with claim; `contradict` retrieves passages with the same entity/time/place and conflicting attribute (query expansion with negation/alternatives, and structured filters on entity & time); `contextualize` retrieves neighbors and corroborating background. Results typed `RetrievedPassage` + relation hint (retrieval hint, not a judgment).
- **Temporal**: filter/boost on `event_time` ranges, with separate fields for original/displayed times; supports "before/after/between"; uses time-confidence and clock-offset hypotheses (EVIDENCE_PROVENANCE).
- **Cross-modal**: text query matched against observation chunks (transcript segments, captions, frame OCR); results return media locators, not just text.
- **Contradiction-focused**: runs `contradict` intent against a claim set (Defense); output feeds `compare_statements`.
- **Graph (POST_MVP)**: NetworkX built from entities/claims visible to the principal.

## Budgets
Per turn: 1 planning call + ≤3 retrieval rounds + ≤1 rerank pass per round. Exceeding → stop with partial results.

## Performance notes (`UNVERIFIED`; measure)
BGE-M3 and the reranker are heavy for limited GPUs; allow CPU/quantized options and caching of *document* embeddings (index-time) — never cache query results across principals.
