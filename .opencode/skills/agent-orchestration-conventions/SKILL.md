---
name: Agent Orchestration Conventions
description: Use when coordinating work through OpenCode development agents/commands or when designing YOURGUILTY runtime agents, orchestration, harness handoffs, and multi-agent workflows.
---

# Agent Orchestration Conventions

## OpenCode development environment
- The primary Build agent is the coordinator: it owns planning, integration decisions, test verification, task/tracker updates, and all Git commits/pushes.
- Seven development subagents live in `.opencode/agents/` (backend-engineer, frontend-engineer, database-engineer, legal-intelligence-engineer, evidence-engineer, security-auditor, test-engineer). These are development helpers, not the courtroom agents inside YOURGUILTY. Do not add extra agents/commands/skills beyond the configured set without an explicit need.
- Subagents receive fresh context: pass the assigned task file, mandatory docs, exact scope, constraints, and expected test/report format. Their permissions restrict edits to their area; subagents must not commit/push or modify protected paths such as `tools/pixel-studio`.
- Use `.opencode/commands/` for repeatable workflows (`/verify-task`, `/run-tests`, `/audit-security`, `/inspect-database`, `/check-roadmap`, `/verify-integrations`) and load skills by exact kebab-case ID.
- Security-boundary work (DB-004/007/008, RAG-003/008, GOV-*, TRU-002/006 and equivalent invariant-touching changes) requires a plan presented for approval before coding. Each task requires dependency verification via `MASTER_TASK_TRACKER.md` and a plan before implementation.
- Run independent tasks in parallel only if there is no dependency between them and they do not edit the same files; coordinate scheduling through the tracker. Never let parallel work overlap shared files or task-completion statuses.
- Review subagent output against acceptance criteria and real test results yourself; do not mark tasks complete or trust self-reported results without verification.

## YOURGUILTY runtime agents
- Seven specialist types (Judge, Prosecutor, Defense, Detective, Witness, Suspect, Jury A/B/C) share one harness and differ through `AgentPolicy` / prompt / tool / retrieval / workflow configuration; no generic chatbot and no per-role codebases.
- The Trial Orchestrator is deterministic code using LangGraph for resumable workflows, not an LLM agent. Certops: agent activation uses explicit turn tokens, phase, allowed actions, and expected state version. No direct agent-to-agent calls; interaction goes through proposed action -> validation -> event on an authorized channel -> other agents' next permission-scoped context.
- Probabilistic outputs propose; deterministic ValidationOrchestrator + Authorized Executor commit. Agents never write trial state directly; only the Authorized Executor appends events. Enforce `ExecutionLimits` and bounded retries to prevent uncontrolled loops.
- Each agent has defined responsibilities, controlled tool registry scope checks, retrieval policy, memory scope, and state transitions. Private memory stays principal-scoped; shared graph/checkpoint state holds IDs and public cursors only, never private text.
- Follow the documented phase participation matrix and `AgentPolicyRegistry`. Every factual statement carries `evidence_refs`/`claim_refs`; unverifiable refs are rejected rather than repaired. Do not output chain-of-thought into events.
- Record model calls and validation outcomes for replay/audit without leaking secrets or private content to shared sinks. Do not add paid services or provider keys to the frontend.
