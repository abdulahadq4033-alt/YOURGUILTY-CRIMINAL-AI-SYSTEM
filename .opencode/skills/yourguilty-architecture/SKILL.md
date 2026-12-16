---
name: YOURGUILTY Architecture Conventions
description: Use when planning, implementing, or reviewing any YOURGUILTY task to follow the documented modular-monolith architecture, data planes, trust boundaries, ADR rules, and roadmap workflow.
---

# YOURGUILTY Architecture Conventions

## Required reading order
1. `AGENTS.md`
2. `docs/README.md`
3. `docs/MASTER_ARCHITECTURE.md` and `docs/ARCHITECTURAL_DECISIONS.md`
4. Technical Context documents named in the task file
5. The assigned task in `docs/tasks/phase-*/` and `docs/tasks/AGY_WORKFLOW.md`
6. `docs/tasks/MASTER_TASK_TRACKER.md` for dependency status

## Workflow
1. Verify every task dependency is `COMPLETED` in the tracker; stop and report if not.
2. Inspect existing code, migrations, tests, and ADRs. Never overwrite working code.
3. Present an implementation plan (files, order, tests, risks) before writing code. Wait for approval when the task touches a security boundary.
4. Implement only the assigned task and its necessary integration points. Never implement neighboring phase tasks.
5. Run targeted tests plus the full verification commands; update task docs, Completion Report, and tracker only after verification passes.
6. Never change an `APPROVED` ADR. Log genuine architectural problems under "Open issues" in `docs/ARCHITECTURAL_DECISIONS.md` and flag them.

## Structural rules
- Modular monolith in `backend/yourguilty`; `domain` is imported by everyone and imports nothing. Allowed direction: `api -> orchestration -> governance`; `orchestration -> agents`; `agents`/`case_intelligence -> permissions -> store`. Keep `backend/.importlinter` contracts green with `lint-imports`.
- `truth` may only be imported by `truth`, `api.admin` (case creation), and `evaluation`.
- Four separated data planes: Legal Knowledge (`legal_*`), Case Evidence (`case_*` + Postgres/files), Case Graph (rebuilt per principal view), Hidden Truth (`truth` schema/role only).
- A probabilistic component (LLM, LLM-assisted extraction) may propose; only deterministic code (Trial Orchestrator, ValidationOrchestrator, PermissionService, Authorized Executor, evidence workflow, citation verification) may commit.
- Single write path to trial state: agents propose actions; validation and the Authorized Executor apply them to the append-only event log. See `backend-governed-agent-actions`.
- Never conflate visibility (`evidence_grants`), disclosure, admissibility, reliability (Hidden Truth only), and provenance. Grants and admission are separate dimensions (ADR-010).
- Keep provider keys and credentials server-side and redacted; frontend never receives them. Fail closed with uniform errors for missing/unauthorized resources. No paid services, bulk dataset downloads, EMR edits, or unverified large dependencies.
- Prefer existing documented interfaces and shared domain models in `backend/yourguilty/domain` over new frameworks or duplicate schemas.

## Verification baseline (from `backend`)
- `.\.venv\Scripts\python.exe -m pytest -q`
- `.\.venv\Scripts\ruff.exe check .`
- `.\.venv\Scripts\lint-imports.exe`
