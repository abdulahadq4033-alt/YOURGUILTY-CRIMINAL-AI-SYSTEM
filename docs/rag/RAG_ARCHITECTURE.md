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
