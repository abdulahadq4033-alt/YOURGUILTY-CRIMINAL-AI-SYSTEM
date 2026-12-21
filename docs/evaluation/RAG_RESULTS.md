# RAG Evaluation Results — Golden Case (`cases/golden_001`)

Recorded by [`backend/tests/rag/test_golden_case_eval.py`](../../backend/tests/rag/test_golden_case_eval.py) (`TASK-RAG-019`).

> **Environment & honesty disclaimer (`UNVERIFIED` neural scores):**
> - Evaluated against **in-memory Qdrant** (`qdrant-client`) with the real `IndexingPipeline`, `ScopeManager`, `QdrantIndex` sparse lexical vectors, `HybridRetriever`, `BGEReranker` wrapper, and `PermissionAwareRetrievalService`.
> - Because `BAAI/bge-m3`, `FlagEmbedding`, and `torch` are **not installed** in this environment, the dense leg used a deterministic 64-d hashed bag-of-words stand-in (`_HashedBoWEmbedder`) and reranking used a deterministic token-overlap stand-in (`_TokenOverlapRerankerModel`).
> - **Neural `BAAI/bge-m3` dense/reranker quality remains `UNVERIFIED`** until re-run on GPU hardware with `FlagEmbedding`.
> - Corpus size is 10 single-chunk evidence items (`cases/golden_001/bundle/evidence/`); ranking scores saturate quickly on a small corpus.

## Query Set (`8` queries)
- `7` positive principal-scoped queries (`q1_pros_badge`, `q2_pros_meera`, `q3_pros_latch`, `q4_pros_backdated`, `q5_def_alibi`, `q6_def_arjun_clock`, `q7_judge_photo`).
- `1` negative authorization query (`q8_def_cannot_see_keycard`: defense queries `ev_03_keycard_log` content without a grant; must never return `ev_03_keycard_log`).
- Additional spectator check: `"spectator"` receives uniform empty response (`hits == ()`).

## Retrieval Mode Comparison (`top_k = 3`, `rrf_k = 60`)

| Mode | Permission Precision | Hit@1 | Recall@3 | MRR | Total Returned Hits |
|---|---:|---:|---:|---:|---:|
| `dense_only_bow` *(stand-in)* | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |
| `lexical_sparse` *(real Qdrant sparse)* | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 20 |
| `hybrid_rrf_k60` | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |
| `hybrid_rrf_k60_rerank` *(stand-in)* | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |

## RRF `k` Sweep (`hybrid`, `dense_weight = 1.0`, `lexical_weight = 1.0`, `top_k = 3`)

| `rrf_k` | Permission Precision | Hit@1 | Recall@3 | MRR | Total Returned Hits |
|---:|---:|---:|---:|---:|---:|
| `10` | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |
| `30` | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |
| `60` | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |
| `100` | **1.000 (100%)** | 1.000 | 1.000 | 1.000 | 23 |

## Next Calibration Step
Re-run `test_golden_case_eval.py` against a multi-case, multi-chunk corpus with real `BAAI/bge-m3` embeddings and `BAAI/bge-reranker-v2-m3` once `FlagEmbedding` / GPU dependencies are installed to produce non-saturated semantic ablations.
