# Development Roadmap

Phased, testable. Each phase has a folder in `tasks/` with one file per task. AGY works **one task at a time** (see tasks/AGY_WORKFLOW.md). Complexity values are planning estimates, not time claims.

## MVP definition
A headless-then-visual end-to-end fictional trial on one hand-authored **golden case** (text/PDF/image evidence), one model provider, full permission enforcement, action validation and hidden-truth isolation, with verdict report and a replayable event stream. Audio/video ingestion, legal-knowledge RAG, graph retrieval and multi-provider benchmarks are POST_MVP unless a task says otherwise. Permission enforcement, hidden-truth isolation and action validation are **never** deferred.

## Phases
| Phase | Objective | Depends on | Key outputs | Not yet |
|---|---|---|---|---|
| 00 Repository & tooling audit | Verify environment, licenses, datasets, providers, EMR source; create AGENTS.md checks | — | audit reports, verified registries | any application code |
| 01 Foundation | Repo layout, config/secrets, FastAPI skeleton, logging, CI, domain enums | 00 | `backend/yourguilty/{domain,api,core}` | DB tables, agents |
| 02 Database & permissions core | Postgres schema, migrations, grants/admission/event tables, hidden-truth schema boundary, **PermissionService**, canary leak harness | 01 | alembic revisions, `permissions/`, `store/` | ingestion, RAG |
| 03 Evidence ingestion | File store, hashing, PDF/OCR/image (MVP), audio/video (POST_MVP), timestamps, derived observations | 02 | `case_intelligence/ingest/` | embeddings |
| 04 RAG | Chunk metadata, embeddings, Qdrant, BM25, hybrid+RRF, rerank, permission-aware retrieval, claim/temporal retrieval, citations; EMR migration | 02, 03 | `case_intelligence/retrieval/` | graph retrieval, legal RAG |
| 05 Truth Engine | Case bundle schema, isolated truth store, generators, validators, golden case | 02 (parallel to 03/04) | `truth/` | agent runtime |
| 06 Agent harness | Provider interface/router, structured output, context builder, memory, tools, guardrails, replay | 02 (parallel to 03–05) | `harness/`, `providers/` | specialist behavior |
| 07 Governance | Action schemas, validators, policy registry, orchestrator, executor | 02, 06 | `governance/` | graphs |
| 08 Orchestration | State machine, event log, scheduler, LangGraph graphs, recovery | 02, 07 | `orchestration/` | real LLM agents (use scripted fakes) |
| 09 Specialist agents | Judge, Prosecutor, Defense, Detective, Witness, Suspect, Jury configs/prompts/tools | 04, 05, 06, 07, 08 | `agents/` | UI |
| 10 Trial integration | End-to-end trial, verdict report, run API, replay/benchmark harness | 09 | `/trials` API | frontend polish |
| 11 Frontend | React app shell, case/evidence UIs, transcript, controls | 10 (event schema from 08 earlier) | `frontend/` | sprites |
| 12 Courtroom presentation | Renderer decision, sprites, dialogue, objection sequence, audio, camera | 11 (or 08 events for prototype) | `frontend/courtroom/` | asset mass production |
| 13 Testing & hardening | Leak/exposure/outage suites, evals, observability, security scan | continuous from 02; closes after 10 | `tests/`, eval configs | — |

## Parallelism
- After 02: **03, 05, 06** proceed in parallel; 07 needs 06's schemas only for harness integration tasks.
- Frontend prototyping can start after TASK-ORC-002 (event schema) using recorded events.
- Phase 13 tasks TST-001..003 start as soon as the thing they test exists.

## Gates (must pass before the next phase starts)
- G1 (after 02): canary leak harness green against PermissionService unit tests.
- G2 (after 05): golden case passes deterministic validators; Hidden Truth unreachable from agent code (import test).
- G3 (after 08): scripted-agent trial completes, replays identically from event log, survives kill/resume.
- G4 (after 10): real-model trial completes on golden case with zero canary leaks and zero accepted invalid actions.
