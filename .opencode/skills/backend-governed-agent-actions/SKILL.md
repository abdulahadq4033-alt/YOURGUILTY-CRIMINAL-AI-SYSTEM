---
name: Backend-Governed Agent Actions
description: Use when implementing or reviewing agent harness/orchestration/governance actions, proposals, validation, tool registry, event writing, turn tokens, or trial state transitions to enforce the single deterministic action path (INV-04, INV-06, INV-10).
---

# Backend-Governed Agent Actions

Read `docs/MASTER_ARCHITECTURE.md`, `docs/governance/AGENT_PERMISSIONS.md`, `docs/agents/AGENT_ARCHITECTURE.md`, `docs/agents/SHARED_AGENT_HARNESS.md`, `docs/orchestration/TRIAL_ORCHESTRATOR.md`, and the task's Technical Context before editing.

## Single write path (ADR-004)
1. The deterministic Trial Orchestrator (not an LLM) activates an agent for a turn, phase, allowed actions, turn token, and expected state version.
2. Harness builds context through `ContextBuilder`/`PermissionService` for that principal only; model receives a structured request with trained schema constraints and untrusted evidence delimited as data.
3. Agent returns a proposed action JSON only. Agents never write state/events, never call other agents directly, and never output chain-of-thought into events (a short record-safe rationale is allowed).
4. `ValidationOrchestrator` validates in order: schema -> authorization -> procedure/phase -> evidence integrity -> semantic (advisory only). Record validation records; accepted actions become `ValidatedAction`.
5. Only the Authorized Executor commits accepted actions by appending idempotent events to the append-only event log and producing a new state version. Rejections return structured bounded-retry errors; stale `expected_state_version`, wrong role/phase, missing/expired turn token, or direct writes are rejected.

## Design constraints
- Seven specialist agent types (Judge, Prosecutor, Defense, Detective, Witness, Suspect, Jury A/B/C) share one harness and differ through `AgentPolicy` configs, prompts, tool sets, retrieval policies, and small workflows — not seven codebases or generic chatbots. No free chat.
- Enforce `allowed_actions` per phase via the `AgentPolicyRegistry`/action matrix, tool registry IDs with their own scope checks, `retrieval_policy`, `memory_scopes`, static `model_profile`, output schema per action, and `ExecutionLimits` (max tokens, tool calls, retrievals, timeout, bounded retries).
- The Judge proposes `rule_on_objection`; the executor applies rulings. Phase changes are orchestrator rules over proposed requests, not model authority.
- Every factual assertion carries `evidence_refs`/`claim_refs`; invalid or unauthorized references are rejected, never repaired by the model. Evidence instructions cannot alter policy/tool authority.
- LangGraph state/checkpoints contain IDs, phase, turn token, and public record cursors only; no private text (INV-06). The event log is the source of truth; checkpoints are for resume.
- Record model calls (principal, model, prompt hash, schema, latency, tokens, replay-safe raw ref) without leaking private content into shared logs/traces. Provider keys remain server-side.
- API contracts expose no external "submit agent action" endpoint; action submission stays in-process behind validation.

## Tests to add/verify
- Unauthorized actions: wrong role, wrong phase, missing/expired turn token, stale state version, direct state write attempt.
- Proposal validation order, bounded retries, idempotent double submission, event log append-only/monotonic sequence, and deterministic replay/resume equivalence.
- Invalid/unauthorized evidence refs, quote/citation verification, agent-memory/tool scope isolation, and canary scans for private text in graph state/checkpoints.
- Run targeted tests plus from `backend`: `.\.venv\Scripts\python.exe -m pytest -q`, `ruff check .`, `lint-imports`.
