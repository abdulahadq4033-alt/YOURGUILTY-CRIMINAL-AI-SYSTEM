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

## Index layout (Qdrant, PROPOSED)
Collections by scope, not one global collection: `case_{case_id}__record` (admitted + record transcript), `case_{case_id}__private__{principal}` (per principal private/granted), `case_{case_id}__judge_review` (submitted pending review). When an item is disclosed/admitted, the executor **copies** its points (or re-points via grant-keyed index) into the target collection — the move is an auditable event. Alternative if collection count is a problem: one collection with payload `scope_key` + mandatory server-injected filter; chosen in TASK-RAG-003 after a leak test (`UNDER EVALUATION`). Dense vector: BGE-M3 (1024-d); sparse vector or separate BM25 for lexical.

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
