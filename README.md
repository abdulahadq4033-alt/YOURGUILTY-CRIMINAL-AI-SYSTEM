# YOURGUILTY Documentation

YOURGUILTY is a spectator-only, AI-vs-AI fictional courtroom simulation (inspired by Ace Attorney's presentation). All cases are fictional. It is not legal advice and not a legal chatbot.

This folder is both the **technical specification** and the **AGY implementation tracker**. It is documentation only: no application code exists yet.

## Status labels (used everywhere)
`APPROVED` decided, do not change without approval · `PROPOSED` default choice, change allowed via ADR · `UNDER EVALUATION` spike required · `DEFERRED` not in MVP · `NOT APPROVED` rejected. Facts that were not verified are marked `UNVERIFIED`; facts checked during documentation creation are marked `VERIFIED (2026-12-12)`.

## Terminology (use exactly)
| Term | Meaning |
|---|---|
| Principal | Any actor requesting data or acting: an agent instance, the spectator, or a system service |
| Court Record | Official channel: everything admitted/said on the record |
| Evidence grant | A row giving a principal read access to an evidence item (visibility) |
| Admission status | Procedural state: submitted / admitted / excluded (admissibility) |
| Reliability | How trustworthy an item is in the hidden truth model (never shown to agents) |
| Provenance | Where an item or derived observation came from (source, page/timestamp, tool, model version) |
| Hidden Truth | Truth Engine store: real timeline, true events, belief-vs-truth data |
| Case Bundle | Output of the Truth Engine: the publishable case without Hidden Truth |
| Trial Orchestrator | Deterministic controller of phases/turns (not an LLM agent) |
| Agent Harness | Shared execution framework for all LLM agents |
| ValidationOrchestrator | Governance pipeline that validates every proposed agent action |

## Map
- Start: [SYSTEM_OVERVIEW](SYSTEM_OVERVIEW.md) → [MASTER_ARCHITECTURE](MASTER_ARCHITECTURE.md) → [ARCHITECTURAL_DECISIONS](ARCHITECTURAL_DECISIONS.md)
- Plan: [DEVELOPMENT_ROADMAP](DEVELOPMENT_ROADMAP.md), [tasks/](tasks/README.md)
- Reference: [DATA_MODEL](DATA_MODEL.md), [TOOLING_CONFIGURATION](TOOLING_CONFIGURATION.md), [OPEN_SOURCE_REPOSITORIES](OPEN_SOURCE_REPOSITORIES.md), [DATASETS_AND_KNOWLEDGE_SOURCES](DATASETS_AND_KNOWLEDGE_SOURCES.md)
- Subsystems: [agents/](agents/AGENT_ARCHITECTURE.md), [orchestration/](orchestration/TRIAL_ORCHESTRATOR.md), [governance/](governance/GOVERNANCE_ARCHITECTURE.md), [rag/](rag/RAG_ARCHITECTURE.md), [truth_engine/](truth_engine/TRUTH_ENGINE.md), [providers/](providers/MODEL_PROVIDERS.md), [frontend/](frontend/FRONTEND_ARCHITECTURE.md), [evaluation/](evaluation/TESTING_STRATEGY.md), [api/](api/API_CONTRACTS.md), [integration/](integration/EMR_PROJECT_REUSE_STRATEGY.md)

## Local Infrastructure (`docker-compose.yml`)
1. Copy `.env.example` to `.env` and fill in local values (`DATABASE_URL`, `QDRANT_URL`, `TRUTH_DATABASE_URL`, the `POSTGRES_*`/`*_DB_PASSWORD` bootstrap values, and active provider keys).
2. Start PostgreSQL and Qdrant:
   ```powershell
   docker compose up -d
   docker compose ps
   ```
3. `infra/postgres/init.sql` creates least-privilege roles (`app`, `truth_rw`, `readonly_eval`) and isolates schema `truth` from `app`. Role passwords are read from the container environment; no credentials are committed. Default local-dev compose URLs use host port `5434` (via `POSTGRES_PORT`) to avoid colliding with a host/EMR Postgres on `5432`:
   - `DATABASE_URL=postgresql://app:${APP_DB_PASSWORD}@127.0.0.1:5434/yourguilty`
   - `TRUTH_DATABASE_URL=postgresql://truth_rw:${TRUTH_DB_PASSWORD}@127.0.0.1:5434/yourguilty`
   - `QDRANT_URL=http://127.0.0.1:6333`
