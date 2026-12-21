# Architectural Decisions

Statuses per README. Rationale is short on purpose; open an ADR PR before changing an `APPROVED` row.

| ID | Decision | Status | Notes |
|---|---|---|---|
| ADR-001 | Modular monolith, Python 3.12+, FastAPI | APPROVED | Microservices only if a measured need appears |
| ADR-002 | Trial Orchestrator is deterministic code, not an LLM agent | APPROVED | LangGraph used inside it for agent workflows |
| ADR-003 | LangGraph for workflows + checkpoints | APPROVED | Version pinning in TASK-FND-001 |
| ADR-004 | Agents never mutate state; ValidationOrchestrator + Authorized Executor do | APPROVED | |
| ADR-005 | Permission resolution is server-side, before content enters context; metadata filters are not the boundary | APPROVED | |
| ADR-006 | Hidden Truth isolated (separate schema/role, no import path from agents) | APPROVED | |
| ADR-007 | PostgreSQL as main DB; Redis+ARQ/Celery only when long jobs prove necessary | PROPOSED | MVP may run ingestion in an in-process worker |
| ADR-008 | Qdrant as vector DB (hybrid dense+sparse) | PROPOSED | Chroma acceptable as temporary dev backend |
| ADR-009 | Embeddings BGE-M3; reranker BGE Reranker v2-M3 | PROPOSED | Compatibility/hardware to be verified (TASK-AUD-002) |
| ADR-010 | Visibility (grants) and admissibility are separate dimensions | APPROVED | Replaces the 6-state `visibility` enum in the original spec |
| ADR-011 | Jury advisory vs binding is a configuration (`jury_mode`) | APPROVED | Default `advisory` PROPOSED |
| ADR-012 | Courtroom renderer: Godot 4 vs React+PixiJS vs React Canvas/CSS | UNDER EVALUATION | Recommendation in frontend/COURTROOM_PRESENTATION.md; decision pending approval |
| ADR-013 | Dialogic for Godot | UNDER EVALUATION | Only relevant if Godot chosen |
| ADR-014 | Observability: one tracer first (Langfuse **or** Phoenix) + Pytest + Promptfoo | PROPOSED | See TOOLING_CONFIGURATION.md |
| ADR-015 | Providers: Groq, xAI, local llama.cpp behind one interface; no dynamic fallback in benchmarks | PROPOSED | |
| ADR-016 | Truth Engine output is validated deterministically; LLM evaluator is advisory | APPROVED | |
| ADR-017 | Graph retrieval (NetworkX) | DEFERRED | POST_MVP |
| ADR-018 | Legal knowledge RAG (India law corpora) | DEFERRED | POST_MVP; see DATASETS doc |
| ADR-019 | Suspect is a separate agent type sharing the Witness knowledge mechanism | PROPOSED | |
| ADR-020 | PyMuPDF (AGPL-3.0) usage | UNDER EVALUATION | License implications; alternatives Docling/pypdfium2 `UNVERIFIED` |
| ADR-021 | Case evidence uses per-scope Qdrant collections (`record`, `judge_review`, `private:<principal>`) with server-built filters and row post-checks | APPROVED | Owner-approved 2026-12-16; leak-tested in TASK-RAG-003. A single shared collection with a mandatory `scope_key` filter was rejected as the sole boundary: one omitted filter leaks across principals. ADR-008 (Qdrant) remains PROPOSED |

## Unresolved decisions
1. Renderer (ADR-012) and Dialogic (ADR-013).
2. Jury binding vs advisory default; tie-break rule.
3. Spectator omniscience: public-only stream vs optional "director view" showing private channels (post-trial reveal is safest).
4. Redis/ARQ vs in-process worker (ADR-007).
5. Which tracer: Langfuse vs Phoenix.
6. Case modalities for MVP: text/PDF/images only, or include audio/video generation (synthetic audio/video cannot be produced by the Truth Engine without a media generator; user-supplied media breaks ground truth).
7. Cases in India-law context (IPC/BNS naming) vs generic fictional law.
8. Minimum hardware tier for local models (dev machine has limited VRAM — verify in TASK-AUD-002).

## Contradictions between the original specification and these docs (resolved here)
| Original spec | Resolution |
|---|---|
| "Trial Orchestrator **Agent**" | Deterministic controller, not an LLM agent (ADR-002) |
| Judge has "trial-phase management requests" and orchestrator controls phases | Judge may *request* phase changes via an action; orchestrator rules decide |
| Chunk metadata carries `owner`, `visibility`, `allowed_agents` | Metadata is a non-authoritative hint; authoritative ACL resolved from grants at query time (ADR-005, ADR-010) |
| `visibility` enum conflating exposure and admission | Split into grants + admission status |
| Court Reporter/Claim Extractor "deterministic" (earlier draft) | Claim extraction is LLM-assisted; only checks on structured fields are deterministic |
| Spec lists Langfuse and Phoenix, Ragas and DeepEval, Promptfoo | Minimal set first (ADR-014) |
| Spec lists Qdrant "BM25 / Qdrant full-text" | Use Qdrant sparse vectors for lexical retrieval or a separate BM25 index; decided in TASK-RAG-004 |
| Spec: pre-built legal embeddings could be reused | Open India Law embeddings use Voyage voyage-4 vectors (1024-d); they are **not** compatible with BGE-M3 (see DATASETS doc) |

## Open issues log (AGY appends here)
- **2026-12-15 - ING-015 injection annotations are not persisted.** `Chunk.annotations` carries the advisory `injection_suspect` value from `detect_injection_annotations` during chunking, but DB-003 `extracted_chunks` has no annotations column, so `persist_chunks`/`chunk_and_persist` do not store it and persisted rows cannot return it on read. RAG indexing/retrieval (RAG-005 and later) and HAR-010/TST-006 must recompute annotations from chunk text or a future migration must add storage. The detector is heuristic and advisory only, not a security boundary: INV-10 delimiters, instruction-neutralizing framing, and permission checks remain mandatory.
- **2026-12-15 - ING-009 observation supersession, trace authorization, and media-reference columns.** `persist_observation(..., supersedes_id=...)` keeps old `derived_observations` rows and links new ones by `supersedes_id`; no blanket observation reader or index exists yet. RAG-005/RAG-015 indexing and retrieval must select current generations (or filter rows referenced by `supersedes_id`), and `trace_observation_provenance` is an internal metadata-only helper without principal filtering, so any API exposure must authorize through `PermissionService` first. DB-003's `derived_observations` also has no dedicated `evidence_id` or `keyframe_ref` columns: evidence is resolved through `evidence_version_id`, and explicit keyframe file references remain future schema scope.
- **2026-12-15 - ING-006 chunk supersession needs reader filtering.** `persist_chunks(..., supersede_existing=True)` keeps old rows and links new rows via `supersedes_id`; `load_chunk_neighbors` excludes superseded rows, but the existing DB-008/DB-009 chunk readers still return every row for a document. Indexing/retrieval (RAG-005 and later) must select the current generation, or those reader queries should filter rows referenced by `supersedes_id`.
- **2026-12-14 - ADR-020 (PDF engine) remains `UNDER EVALUATION`.** ING-004 shipped the `DocumentParser` interface plus a dependency-free baseline in `backend/yourguilty/case_intelligence/ingest/pdf.py`. The baseline handles simple Latin-1/UTF-16 text, Flate/ASCII filters, PNG predictors, and object streams, but not Type0/CID `/ToUnicode` CMaps or Form XObjects. ING-005's OCR threshold may therefore misclassify CID-encoded text as needing OCR. A full engine (PyMuPDF, Docling, or pypdfium2) must be selected by ADR-020 and swapped behind the same interface; the alternatives' licenses and behavior remain `UNVERIFIED`.
- **2026-12-16 - Open India Law relicensed; RAG-018 must not assume CC-BY-4.0.** `Vaquill-AI/open-india-law` changed its code license from Apache-2.0 to PolyForm Shield 1.0.0 and its data license from CC-BY-4.0 to the Open India Law Data License 1.0 on 2026-12-15. The data license permits most uses except providing a "Competing Product" (the licensor's line of business includes legal data products, APIs, bulk datasets, data feeds, search services, and MCP servers) and requires attribution; the Hugging Face dataset is gated and marked `other`. RAG-018 (POST_MVP) must re-review the license and must not ship the corpus until counsel confirms YOURGUILTY is not a Competing Product. Prefer official government sources or a clearly permissive alternative for the MVP. No dataset was downloaded in AUD-003.
- **2026-12-16 - RAG-003 limits before RAG-005.** The scoped index currently covers evidence chunks only: the mandatory filter requires `evidence_id`, so record-transcript points without one are deferred to RAG-005. Copy-on-disclosure requires an `IndexAuditSink`, but no durable production sink exists yet; RAG-005/Phase 07 must persist the identifier-only events. Per-scope collections duplicate vectors on each disclosure by design; fan-out and storage cost must be measured in RAG-019. Collection metadata relies on Qdrant `config.metadata` (verified on server 1.20.3); a server downgrade needs the documented fallback or a re-index.
- **2026-12-21 - Alembic CLI `-x scope=truth` sets `version_locations` too late.** In `backend/alembic/env.py`, `_target_metadata("truth")` calls `config.set_main_option("version_locations", "alembic/versions_truth")` after Alembic's `command.py` has already initialized `ScriptDirectory` from `alembic.ini`, so `alembic -x scope=truth upgrade head` picks up the app migrations instead of `alembic/versions_truth`. Until fixed (e.g., a separate `alembic_truth.ini` or pre-configured `Config`), run truth migrations by setting `version_locations = alembic/versions_truth` on the Alembic `Config` object before invoking `command.upgrade`.
