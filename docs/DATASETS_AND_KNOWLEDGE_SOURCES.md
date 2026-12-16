# Datasets and Knowledge Sources

Checked **2026-12-16** from primary sources: Hugging Face dataset/model APIs and cards, GitHub LICENSE/README files, and the official service pages. **No dataset, model, or repository was downloaded.** `VERIFIED` means the value was read from the named primary source; `UNVERIFIED` means it was not checked or the check failed. Licenses can change, so re-check before ingestion or redistribution.

## Four-plane separation

| Plane | Examples | Notes |
|---|---|---|
| Legal Knowledge | Statutes, judgments, precedents | Never mixed into Case Evidence collections; separate Qdrant collections `legal_*` |
| Case Evidence | Generated/ingested case documents, images, audio, video | Per case, permission-controlled |
| Case Graph | Entities, events, claims, relationships | Derived from authorized evidence |
| Hidden Truth | Real timeline, character knowledge, belief-vs-truth | Separate DB schema/role; no embeddings; no retrieval path |

## 1. Open India Law — `Vaquill-AI/open-india-law` (DEFERRED, POST_MVP — LICENSE REVIEW)

**License changed on 2026-12-15.** Re-check before any use; do not repeat the old CC-BY-4.0 assumption.

- **Code:** PolyForm Shield License 1.0.0 from 2026-12-15. Code obtained before that date was Apache-2.0. The repository's `LICENSE` says the license covers the scripts and code.
- **Data:** Open India Law Data License 1.0 from 2026-12-15 (`SPDX-License-Identifier: LicenseRef-Open-India-Law-Data-1.0`). Material obtained before that date was CC-BY-4.0. The Hugging Face dataset `vaquill/open-india-law` is gated (`auto`) and its license field is `other`.
- **What the data license permits:** use, copy, and adaptation for any permitted purpose **except providing a Competing Product**. The text gives examples of permitted use: research, teaching, statistics, use inside an organization, training/evaluating a model, and an application that shows individual provisions or judgments to its own users. The licensor's stated line of business includes legal data products, APIs, bulk datasets, data feeds, search services, and MCP servers. Commercial data-product use requires contacting the licensor. Attribution is required.
- **Underlying legal text:** Indian statutes and judgments are government works under the Copyright Act 1957; reproduction is lawful under s.52(1)(q)(ii)/(iv) subject to conditions. The licensor states it cannot license the underlying text. The data license covers the compilation, structure, identifiers, metadata, and embeddings.
- **Contents (README, 2026-12-16):** 12,848,644 court judgments (Supreme Court + 25 High Courts, 1950–2025; district courts not included), 813,168 tribunal/regulator matters, 22,265 enactments, and 1,098,577 legislation sections. The dataset card previously listed 26 judgment files, 32.6M chunks, and 53.6 GB; those figures were not re-measured here.
- **Embeddings (dataset card):** published Qdrant snapshots use Voyage AI `voyage-4`, 1024-d cosine (463.6 GB). They are not compatible with BGE-M3 queries. Options remain: re-embed a filtered subset with BGE-M3, use sparse/BM25 only, or use voyage-4 (paid API; cost and terms `UNVERIFIED`).
- **Caveats:** point-in-time archive, not current law, not legal advice. Some sources required Indian IPs for scraping (irrelevant for Parquet). The new data license is not an OSI open-source license.
- **Ingestion stance:** the POST_MVP task RAG-018 must not assume CC-BY-4.0 and must not ship the corpus until license counsel confirms YOURGUILTY is not a Competing Product. Prefer official government sources or a clearly permissive alternative for the MVP. If the subset is used later: select only central criminal statutes and a few thousand Supreme Court chunks, stream Parquet shards, preserve `source_url`, and label every answer "simulation context only".

## 2. IL-PCSR — `Exploration-Lab/IL-PCSR` (OPTIONAL, evaluation only)

VERIFIED 2026-12-16: license **CC-BY-NC-SA 4.0**, gated, requires agreeing to **non-commercial research only** and **no redistribution**. Configurations: `queries` (train 5,017 / dev 627 / test 627), `statutes` (936 candidates), `precedents` (3,183 candidates); 135 MB. Query fields: `id, case_title, date, jurisdiction, text, rhetorical_roles, relevant_statutes, relevant_statute_ids, relevant_precedents, relevant_precedent_ids`; qrels are the relevant-id lists. Use only to benchmark legal retrieval in a non-commercial setting. Do not ship it or commercial derivatives. Not needed for courtroom evidence RAG.

## 3. ILDC / CJPE — `Exploration-Lab/CJPE` (OPTIONAL, research only)

VERIFIED 2026-12-16:

- Corpus: about 35,000 Indian Supreme Court judgment documents, with gold decision labels and expert explanation annotations on a test portion.
- Code: GPL-3.0.
- Access: available **by request** through the CJPE repository; the data is not a public pip/npm dependency.
- License: the ACL/arXiv paper states **CC-BY-NC-SA 4.0**; the repository `Data/README.md` says the data is free for academic research and **commercial usage is not allowed** and elsewhere labels it **CC BY-NC 4.0**. The exact ShareAlike term is therefore `UNVERIFIED`; treat the corpus as **non-commercial either way** and do not commercialize it.
- Use: optional legal-NLP/benchmark experiments only. Not a runtime source and not case evidence.

## 4. Kanoon.dev — hosted API and MCP (OPTIONAL, dev research only)

VERIFIED 2026-12-16 from `https://api.kanoon.dev/`:

- **Service:** hosted, read-only HTTP API and Streamable-HTTP MCP at `https://api.kanoon.dev/mcp`; free, no signup, no API key. The ZeroINTO registry listed MCP `v0.1.1` on 2026-12-16; the server also exposes a `Kanoon-Version` header.
- **Coverage:** Supreme Court judgments from the open dataset, 1950 onward (about 38,000); Gujarat High Court orders from January 2024 onward (about 19,000). Statutes: Constitution, BNS, BNSS, BSA, and the repealed IPC, CrPC, and Indian Evidence Act, mapped old-to-new. No other High Courts, tribunals, district courts, or Acts are indexed.
- **Source-data license:** the judgments come from the open SC/HC datasets on AWS, **CC-BY-4.0**. Cite `source.pdf_url`, the page number, and `source.attribution`.
- **Limits:** 60 requests/minute per caller; machine-extracted text; scanned PDFs may return `409 text_unavailable`; a zero-result search does not prove that a document does not exist.
- **Privacy:** Kanoon records request path and query string (including search terms), status, timing, user agent, accept header, referrer hostname, country, and optional session/MCP tool arguments. Raw IP addresses, cookies, auth headers, and request bodies are not stored; email-like strings and common token patterns are redacted, but this is not full anonymization. Request records are kept in private storage indefinitely; search events, feedback, and coverage requests are deleted after 30 days. **Do not send confidential case facts, private prompts, credentials, or personal data.**
- **Use:** optional developer research aid only. It is not a product runtime dependency and must not receive case evidence or Hidden Truth. The MCP implementation license is not published (`UNVERIFIED`).

## 5. OpenNyAI — library and datasets (OPTIONAL, legal-NLP research)

VERIFIED 2026-12-16:

- **Library:** `opennyai` `0.0.15`, **MIT**, Python >= 3.13 per PyPI metadata; `pip install opennyai`; downloads models at runtime. The library provides NER, rhetorical-role classification, and extractive summarization for Indian judgments.
- **Datasets (Hugging Face, all gated `auto`):**

| Dataset | License | Notes |
|---|---|---|
| `opennyaiorg/InJudgements_dataset` | Apache-2.0 | Gated; accept terms before download |
| `opennyaiorg/InRhetoricalRoles` | Apache-2.0 | Gated; accept terms before download |
| `opennyaiorg/InLegalNER` | MIT | Gated; accept terms before download |
| `opennyaiorg/InLegalSegmentation` | `UNVERIFIED` | API returned 401; do not assume a license |

- **Models:** `opennyaiorg/en_legal_ner_trf`, `en_legal_ner_sm`, `InRhetoricalRoles`, and `InExtractiveSummarizer` are **Apache-2.0** and not gated (checked 2026-12-16). Other OpenNyAI models may differ; check each card.
- **Use:** optional legal-NLP experiments. Do not mix these datasets into Case Evidence or `legal_*` production collections without a separate ingestion task and license review. The library is not a source of case evidence.

## 6. India Code — official portal and mirrors (SOURCE UNDER LEGAL REVIEW)

VERIFIED 2026-12-16:

- **Official portal:** `https://www.indiacode.gov.in/` (the older `indiacode.nic.in` address shows a migration notice). It is the Legislative Department/Ministry of Law and Justice repository for Central, State, and Union Territory legislation.
- **License:** no blanket open-data license was found. NIC's general terms require permission before reproducing portal material and require accurate attribution. The portal's disclaimer provides the material "as is" and does not warrant currency or completeness.
- **Statutory exception:** the Copyright Act 1957 treats statutes and judgments as government works, but s.52(1)(q)(ii) permits reproducing an Act when it is published together with commentary or other original matter, and s.52(1)(q)(iv) permits reproducing a judgment/order unless the court prohibits it. This is a statutory exception, not an open license.
- **Third-party mirror:** `https://indiacode.ecourtsindia.com/data/` releases its structured layer (acts, sections, mappings, cross-references) under **CC-BY-4.0**; it republishes statutory text under s.52(1)(q)(ii) and states that it is not the authoritative text. Attribute "IndiaCode by eCourtsIndia" with a link.
- **Use:** cite the official source and section; do not bulk-scrape or redistribute the official portal without legal review. For machine-readable structure, prefer a clearly licensed source and keep the Gazette/official PDF as the authority.

## 7. "Indian Case Law Toolkit" — unresolved name (UNVERIFIED)

No exact GitHub repository, PyPI package, or npm package with this name was found on 2026-12-16. Searches returned unrelated Indian legal-research projects rather than a single toolkit. Treat the name as **UNVERIFIED**: do not adopt it, and do not conflate it with OpenNyAI, `bharat-courts`, or any other project until the exact source URL/package and license are supplied.

## 8. Kaggle notebook — `meenalsinha/kaggle-training-notebook` (UNVERIFIED, NOT APPROVED)

The fetch returned only page metadata ("Using data from multiple data sources"); notebook code and attached datasets were **not retrievable**. A notebook is not a dataset. TASK-AUD-005 must open it in a browser, list attached input datasets, check each source license/schema, and decide. Until then: not approved, not a dependency.

## 9. Synthetic case dataset (core, MVP)

The Truth Engine is the primary data source. A **Case Bundle** (published) and **Truth Package** (hidden) are produced per case. Spec: `truth_engine/CASE_GENERATION.md`. Directory layout:

```
cases/<case_id>/
  bundle/            # publishable: manifest.json, characters.json (public fields), evidence/*, statements/*, initial_distribution.json
  truth/             # HIDDEN: truth.json, timeline.json, beliefs.json, evidence_origins.json, contradictions.json (not indexed, not mounted for agents)
  labels/            # evaluation labels: verdict_truth, expected_contradictions, expected_citations
```

Bundle manifest required fields: `case_id, schema_version, generator_version, seed, jurisdiction_profile, evidence[] (evidence_id, media_type, file, sha256, initial_owner), principals[], initial_grants[], statements[], planted_contradiction_ids_hidden:false`. The Truth Package references the same IDs. Dataset-level metadata for benchmarking: difficulty, number of planted contradictions, modalities, culprit identity (label only).

## Selection guidance

| Need | Preferred source | Avoid |
|---|---|---|
| Core case evidence | Synthetic Case Bundle + hidden Truth Package | External legal corpora in Case Evidence collections |
| Legal citations in the simulation | Official India Code / statute PDFs, cited by section | Bulk copying the portal without permission |
| Optional legal-NLP experiments | OpenNyAI permissively licensed datasets/models | Mixing them into case evidence or assuming all OpenNyAI assets share one license |
| Optional Indian legal research | Kanoon.dev MCP, with non-confidential queries only | Sending case facts, prompts, or credentials to a hosted service |
| Non-commercial retrieval benchmarking | IL-PCSR / ILDC | Shipping the data or commercial derivatives |
| Open India Law | Defer until the 2026-12-15 license review is complete | Assuming the old CC-BY-4.0 terms still apply |
