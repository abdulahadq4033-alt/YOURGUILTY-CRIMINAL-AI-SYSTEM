# EMR Project Reuse Strategy

Source project: **EMR-RAG-Medical-Document-Intelligence** (separate repository). **Source access status: BLOCKED — repository path/source not available while this documentation was written.** Everything below about EMR internals comes from the project owner's description and is `UNVERIFIED` until TASK-EMR-001..008 inspect the real repo. No file, class or endpoint names are asserted.

## Principles
1. Selective code/design reuse, not a permanent dependency. YOURGUILTY never imports from, connects to, or deploys the EMR app or its databases.
2. The EMR repository is read-only: no modification, rename, deletion or overwrite.
3. Reuse happens by copying audited modules into `case_intelligence/` behind interfaces, with new tests.
4. Medical-specific logic (patients, doctors, clinical prompts, medical permissions) is not migrated.
5. EMR's RAG does not automatically satisfy YOURGUILTY's security requirements; those are new work (see below).

## Owner-described EMR components (to verify)
FastAPI · React+Vite · PyMuPDF · Tesseract · Sentence Transformers · ChromaDB · SQLite metadata · PostgreSQL (dummy EMR data) · Pydantic · Qwen via llama.cpp · guardrails · hybrid retrieval/BM25 · reranking · context construction · document processing. Planned/explored (may not exist): LangChain, LangGraph, MCP servers, Phoenix, Promptfoo, DeepEval, Ragas, Docling, PaddleOCR, MarkItDown, Semgrep, Sentry.

## Feature gap matrix
| YOURGUILTY need | Supported by EMR? | Action |
|---|---|---|
| Case-level isolation | unknown | build (collections/scope keys) |
| Agent-level evidence permissions | no (medical permissions differ) | build PermissionService |
| Disclosure management | no | build |
| Admissibility tracking | no | build |
| Evidence provenance/locators incl. timestamps | partial? (page citations claimed) | extend |
| Claim-oriented / contradiction / temporal retrieval | no | build |
| Witness/suspect-specific knowledge indexes | no | build |
| Hidden truth isolation | no | build |
| Multimodal evidence indexing | PDF/OCR only (claimed) | build |
| Courtroom citation verification | citation formatting (claimed) | extend with quote verification |
| Embeddings (Sentence Transformers) | yes (claimed) | adapt to BGE-M3 |
| ChromaDB | yes (claimed) | replace with Qdrant (PROPOSED) or keep temporarily behind interface |
| Hybrid/BM25/rerank/context assembly | yes (claimed) | adapt |
| Guardrails | yes (claimed) | adapt concept, new rules |
| Provider adapters (llama.cpp) | yes (claimed) | fold into providers/ |

## Process
Audit (phase 00 EMR tasks) → decide categories A/B/C by real inspection → define module boundaries and interfaces → migrate with tests (phase 04 EMR tasks) → validate with courtroom test cases. See EMR_COMPONENT_AUDIT.md, RAG_COMPONENT_MIGRATION.md, MIGRATION_TASKS.md.
