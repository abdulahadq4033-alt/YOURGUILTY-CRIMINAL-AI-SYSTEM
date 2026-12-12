# Datasets and Knowledge Sources

Checked 2026-12-12 by fetching the pages (VERIFIED = read from the page; anything else UNVERIFIED). **No dataset has been downloaded.** Two of three HF datasets are gated (login + terms required).

## Four-plane separation
| Plane | Examples | Notes |
|---|---|---|
| Legal Knowledge | Statutes, judgments, precedents | Never mixed into Case Evidence collections; separate Qdrant collections `legal_*` |
| Case Evidence | Generated/ingested case documents, images, audio, video | Per case, permission-controlled |
| Case Graph | Entities, events, claims, relationships | Derived from authorized evidence |
| Hidden Truth | Real timeline, character knowledge, belief-vs-truth | Separate DB schema/role; no embeddings; no retrieval path |

## 1. Open India Law — `vaquill/open-india-law` (DEFERRED, POST_MVP)
VERIFIED: license **CC-BY-4.0** for data/compilation (scripts Apache-2.0); free incl. commercial use with attribution; gated on HF (must accept terms). Snapshot `v2026.08`. Contents: 12.8M court judgments (SC + 25 High Courts, 1950–2025; district courts **not** included), 813K tribunal/regulator matters (index only; PDFs without text), 22,265 enactments and 1.1M legislation sections (India Code), regulator provisions. Judgment rows are one **chunk** per row (group by `case_id`, order by `chunk_index`): 26 judgment files, 32.6M chunks, 53.6 GB. Legislation fields include `act_id`, `title`, `section_number`, `section_title`, `text`, `act_status`, `section_status`, `state`, `year`, `source_url`. Subsets named in the loader: `judgments`, `legislation`, `regulations`.
- **Embeddings are published as Qdrant snapshots (463.6 GB) using Voyage AI voyage-4, 1024-d cosine.** They are *not* usable with BGE-M3 queries; the dataset itself says to embed queries with voyage-4. Options: (a) re-embed a filtered subset with BGE-M3 (recommended), (b) use sparse/BM25 only, (c) use voyage-4 (paid API, license/cost `UNVERIFIED`).
- Caveats (VERIFIED from card): point-in-time archive, not current law, not legal advice; some sources need Indian IPs for scraping (irrelevant if using Parquet).
- **Filtered ingestion strategy**: only (1) legislation: central Acts relevant to criminal procedure/offences (e.g., penal code, criminal procedure, evidence acts — exact act IDs to be determined in TASK-RAG-018 from the `legislation` subset), `section_status=in_force`; (2) a few thousand Supreme Court judgment chunks selected by metadata; stream Parquet shards, never the full 53.6 GB. Provide `source_url` citations.
- Currency: law may have been replaced (e.g., new criminal codes); label every legal answer "simulation context only".

## 2. IL-PCSR — `Exploration-Lab/IL-PCSR` (OPTIONAL, evaluation only)
VERIFIED: license **CC-BY-NC-SA 4.0**, gated, requires agreeing to **non-commercial research only** and **no redistribution**. Configs: `queries` (train 5,017 / dev 627 / test 627), `statutes` (936 candidates), `precedents` (3,183 candidates); 135 MB. Query fields: `id, case_title, date, jurisdiction, text, rhetorical_roles, relevant_statutes, relevant_statute_ids, relevant_precedents, relevant_precedent_ids`; qrels = relevant id lists. Use only to benchmark legal retrieval in a non-commercial setting; **do not ship it or commercial derivatives**. Not needed for courtroom evidence RAG.

## 3. ILDC / Open Justice India — `openjustice-in.github.io` (RESEARCH, not a runtime dependency)
VERIFIED: the page is an index of Indian legal-data efforts (not itself a dataset). It lists ILDC (35K Supreme Court cases, **CC-BY-NC-4.0**, research/non-commercial, available **by request** via the CJPE repo), Dattam Labs High Court judgments on AWS Open Data (CC-BY-4.0, ~1 TB), DAKSH (CC-BY-NC-4.0, form currently inaccessible), Development Data Lab judicial dataset (ODbL-1.0, 81M lower-court case records). ILDC schema/access: `UNVERIFIED` (not fetched). Not mandatory; use only for optional experiments.

## 4. Kaggle notebook — `meenalsinha/kaggle-training-notebook` (UNVERIFIED, NOT APPROVED)
The fetch returned only page metadata ("Using data from multiple data sources"); notebook code and attached datasets were **not retrievable**. A notebook is not a dataset. TASK-AUD-005 must open it in a browser, list attached input datasets, check each source license/schema, and decide. Until then: not approved, not a dependency.

## 5. Synthetic case dataset (core, MVP)
The Truth Engine is the primary data source. A **Case Bundle** (published) and **Truth Package** (hidden) are produced per case. Spec: truth_engine/CASE_GENERATION.md. Directory layout:
```
cases/<case_id>/
  bundle/            # publishable: manifest.json, characters.json (public fields), evidence/*, statements/*, initial_distribution.json
  truth/             # HIDDEN: truth.json, timeline.json, beliefs.json, evidence_origins.json, contradictions.json (not indexed, not mounted for agents)
  labels/            # evaluation labels: verdict_truth, expected_contradictions, expected_citations
```
Bundle manifest required fields: `case_id, schema_version, generator_version, seed, jurisdiction_profile, evidence[] (evidence_id, media_type, file, sha256, initial_owner), principals[] , initial_grants[], statements[], planted_contradiction_ids_hidden:false`. The Truth Package references the same IDs. Dataset-level metadata for benchmarking: difficulty, number of planted contradictions, modalities, culprit identity (label only).
