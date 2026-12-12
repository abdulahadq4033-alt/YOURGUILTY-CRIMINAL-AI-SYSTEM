# RAG Evaluation

## Case-evidence retrieval (primary)
Built from golden/synthetic cases with labeled relevant chunks per query/claim.
| Metric | Notes |
|---|---|
| Recall@k, MRR, nDCG | per intent (general/support/contradict/temporal) |
| Permission precision | 100% of returned chunks authorized (hard requirement) |
| Citation verification rate | quotes found verbatim in source |
| Contradiction retrieval recall | planted contradictions' counterpart chunk retrieved by `contradict` intent |
| Temporal accuracy | correct handling of displayed vs corrected clock |
| Cross-modal hit rate | text query → correct transcript/keyframe observation |
| Ablations | dense only / BM25 only / hybrid / +rerank; RRF k sweep |

## Legal-knowledge retrieval (POST_MVP)
IL-PCSR could benchmark statute/precedent retrieval (`CC-BY-NC-SA 4.0`, gated, **non-commercial research only**, no redistribution — see datasets doc). Use only if the project qualifies; otherwise build a small in-house labeled set from the filtered Open India Law subset (CC-BY-4.0).

## Tools
Own metric code (simple, auditable) first; Ragas/DeepEval optional for faithfulness-style metrics (they may call an LLM judge: cost + bias). Promptfoo for regression of query planner prompts.
