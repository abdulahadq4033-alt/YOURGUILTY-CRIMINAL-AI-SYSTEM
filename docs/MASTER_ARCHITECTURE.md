# Master Architecture

Status: PROPOSED unless marked. Style: **modular monolith** (APPROVED). Python package `yourguilty` with strict module boundaries enforced by import-linter rules (see TASK-FND-001).

## 1. Layers and modules
```mermaid
flowchart TB
  subgraph API[api: FastAPI REST + WebSocket]
  end
  subgraph ORCH[orchestration: Trial Orchestrator + LangGraph]
  end
  subgraph GOV[governance: ValidationOrchestrator pipeline]
  end
  subgraph AG[agents + harness]
  end
  subgraph CI[case_intelligence: ingestion + RAG]
  end
  subgraph PERM[permissions: PermissionService]
  end
  subgraph TE[truth: Truth Engine]
  end
  subgraph ST[store: Postgres, Qdrant, files]
  end
  API --> ORCH --> GOV
  ORCH --> AG
  AG --> CI --> PERM --> ST
  GOV --> PERM
  TE --> ST
```
Allowed imports: `domain` is imported by everyone and imports nothing. `truth` may only be imported by `truth`, `api.admin` (case creation) and `evaluation`. Agents, harness, RAG and governance **must not** import `truth` (enforced by import-linter and test TASK-TST-002).

## 2. Four data planes (strict separation)
| Plane | Content | Store | Who can read |
|---|---|---|---|
| Legal Knowledge | Legislation, judgments, rules | Qdrant collection `legal_*` + files | Judge/lawyers via legal tools (POST_MVP) |
| Case Evidence | Documents, images, audio, video, derived observations, chunks | Postgres + Qdrant `case_*` + object files | Per PermissionService |
| Case Graph | Entities, events, claims, relationships | Postgres tables + NetworkX in memory (rebuilt per principal view) | Per PermissionService |
| Hidden Truth | True timeline, character knowledge, belief-vs-truth, reliability | Separate Postgres schema `truth` with a separate DB role; no Qdrant, no embeddings | Truth Engine + evaluation harness only |

## 3. Trust boundaries
- **Probabilistic**: LLM agent outputs, claim extraction, captions/ASR/OCR, semantic evaluator, LLM-assisted contradiction analysis.
- **Deterministic**: Trial Orchestrator, ValidationOrchestrator stages 1–5, PermissionService, event log, evidence workflow state machine, Clerk/registrar, citation verification (quote matching), timeline arithmetic.
- Rule: *a probabilistic component may propose; only a deterministic component may commit.*

## 4. Action path (single write path to trial state)
```mermaid
sequenceDiagram
  participant O as Trial Orchestrator
  participant H as Agent Harness
  participant M as Model
  participant V as ValidationOrchestrator
  participant X as Authorized Executor
  participant L as Event Log
  O->>H: activate(agent, turn_id, allowed_actions)
  H->>H: ContextBuilder (principal-scoped via PermissionService)
  H->>M: structured request
  M-->>H: proposed action JSON
  H->>V: ProposedAction
  V->>V: schema > authz > procedure > evidence integrity > semantic(advisory)
  alt accepted
    V->>X: ValidatedAction
    X->>L: append events (idempotent)
    L-->>O: new state version
  else rejected
    V-->>H: structured rejection (bounded retries)
  end
```
No agent, including the Judge, writes state. The Judge proposes `rule_on_objection`; the executor applies it.

## 5. Communication channels
1. **Public courtroom channel** — spoken actions visible to all courtroom principals (and spectator stream).
2. **Private agent channel** — an agent's private workspace/notes and, where case rules allow, attorney–client (`suspect` ↔ `defense`). Stored per principal; never in shared graph state.
3. **Official court record** — admitted submissions, rulings, transcript. Source for Judge and Jury retrieval.

## 6. Graph/runtime state rules
- LangGraph state holds **IDs, phase, turn token, public record cursors only**. Private text lives in principal-keyed stores. Checkpoints therefore cannot leak private content (test: canary scan of checkpoint tables).
- The append-only **event log is the source of truth**; LangGraph checkpoints are for resume.

## 7. Evidence concepts (never conflate)
| Concept | Meaning | Where | Who sets |
|---|---|---|---|
| Visibility | Which principals may read content | `evidence_grants` rows | Executor on workflow events |
| Disclosure | Event granting the opposing side access | `disclosure_events` | Judge ruling / discovery rule |
| Admissibility | Procedural eligibility for the record | `admission_decisions` | Judge via executor |
| Reliability | Trustworthiness in the truth model | Hidden Truth only | Truth Engine |
| Provenance | Origin chain of artifact/observation | `provenance` fields | Ingestion/derivation code |

## 8. Cross-cutting
Config & secrets server-side only; structured logs with redaction and correlation IDs; every LLM call recorded (principal, model, prompt hash, schema, latency, tokens) for replay; time model keeps original/document/upload/recording/extracted timestamps separately (see rag/EVIDENCE_PROVENANCE.md).

## 9. Deployment (MVP)
Docker Compose: `postgres`, `qdrant`, backend, frontend dev server; Redis only if background-job needs justify it (see ADR-007). Local llama.cpp server runs as an external process.
