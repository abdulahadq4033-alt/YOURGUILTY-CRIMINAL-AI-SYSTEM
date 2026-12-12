# System Overview

## Product
A user creates or selects a fictional criminal case. The Truth Engine generates a hidden ground truth and a publishable Case Bundle (documents, images, statements, optionally audio/video). Agents with **private knowledge and conflicting objectives** investigate, question, argue, object, deliberate and reach a verdict. The user watches through a pixel-art courtroom driven by semantic events.

## Principles (priority order)
1. Evidence-grounded reasoning — every factual assertion cites an evidence/claim ID that the backend can verify.
2. Independent agents — no agent-to-agent free chat; communication is via validated structured actions.
3. Controlled information access — enforced in the backend before content reaches a model.
4. Procedural consistency — a deterministic Trial Orchestrator owns phases and turns.
5. Reproducible execution — event log + recorded model outputs allow replay.
6. Traceable evidence/claims — provenance on every derived artifact.
7. Courtroom drama — presentation is a view over events, never a source of truth.

## Non-goals
Legal advice; unrestricted roleplay; agents inventing evidence; a trusted LLM judge of correctness; microservices (modular monolith first).

## Actors
| Actor | Kind | Knows |
|---|---|---|
| Judge (George) | LLM agent | Court Record, submitted evidence, rules |
| Prosecutor / Defense | LLM agents | Own assigned + disclosed evidence, private workspace |
| Detective | LLM agent (bounded phases) | Assigned investigation material |
| Witnesses / Suspect | LLM agents | Own knowledge sheet + disclosed info |
| Jurors A/B/C | LLM agents | Admitted evidence + transcript |
| Trial Orchestrator, Clerk, Permission Service, ValidationOrchestrator | Deterministic code | Everything they need, never exposed to agents |
| Truth Engine | Generator + isolated store | Hidden Truth (offline/pre-trial) |
| Spectator | Human | Public stream (omniscient mode is a separate configurable policy, `UNDER EVALUATION`) |

## High-level flow
```mermaid
flowchart LR
  U[User] --> C[Create/select case]
  C --> TE[Truth Engine]
  TE --> CB[Case Bundle + Hidden Truth]
  CB --> ING[Ingestion + Index]
  ING --> INV[Investigation]
  INV --> TR[Trial: orchestrated]
  TR --> V[Verdict + report]
  TR -- events --> FE[Courtroom UI]
```
