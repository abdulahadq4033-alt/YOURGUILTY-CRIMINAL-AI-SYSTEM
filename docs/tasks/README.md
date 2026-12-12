# Tasks

This folder is the implementation tracker for Google Antigravity (AGY). One task = one markdown file with objective, dependencies, steps, acceptance criteria, tests and a completion report.

- [MASTER_TASK_TRACKER.md](MASTER_TASK_TRACKER.md) — all 186 tasks, statuses, dependencies, milestone table
- [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md) — derived phase graph, strict prerequisites, parallel groups, critical path
- [AGY_WORKFLOW.md](AGY_WORKFLOW.md) — how to assign and verify tasks

## Conventions
- IDs: `TASK-<AREA>-NNN` (AUD audit, EMR reuse, FND foundation, DB database, ING ingestion, RAG retrieval, TRU truth engine, HAR harness, GOV governance, ORC orchestration, AGT agents, TRL trial integration, FE frontend, CRT courtroom, TST testing).
- Folder = phase (`phase-NN-*`). EMR-011..015 live in phase 04 because they modify the RAG package.
- Scope: `MVP`, `POST_MVP`, `OPTIONAL`, `RESEARCH`. Only MVP tasks are required for the first end-to-end trial.
- Complexity (SMALL/MEDIUM/LARGE) is a planning estimate, not a time claim.
- Task files were generated from a task table; after generation they are edited by hand and the files are the source of truth.

## Tasks that need owner input
- TASK-AUD-007 (provider API keys), TASK-AUD-004/005 (dataset access, browser session), TASK-EMR-001..015 (EMR repository path), TASK-AUD-008 and TASK-CRT-001 (owner decisions).

## Gates
G1 after DB-010 · G2 after TRU-007 · G3 after ORC-011 · G4 after TRL-001 (see DEVELOPMENT_ROADMAP.md).
