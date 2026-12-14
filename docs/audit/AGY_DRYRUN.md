# AGY Workflow Dry-Run Report (`TASK-AUD-006`)

Date: 2026-12-13  
Task: `docs/tasks/phase-00-repository-audit/TASK-AUD-006-dry-run-agy-workflow-on-the-documentation.md`  
Dependency Check: `TASK-AUD-001` is `COMPLETED` in `docs/tasks/MASTER_TASK_TRACKER.md`.  
Scope: Documentation and workflow verification only (no application code created, no dependencies installed, no datasets or models downloaded, no changes to `tools/pixel-studio`).

---

## 1. Documentation Reading Verification

The following authoritative documents were read and cross-checked in the required order:

1. **Root & Governance Rules**: `AGENTS.md`, `README.md`, `docs/README.md`, `docs/governance/SECURITY_POLICIES.md`, `docs/tasks/AGY_WORKFLOW.md`, `docs/tasks/README.md`, `docs/tasks/MASTER_TASK_TRACKER.md`, `docs/tasks/DEPENDENCY_GRAPH.md`.
2. **Core Architecture & Decisions**: `docs/MASTER_ARCHITECTURE.md` (note: no `docs/architecture/` directory exists; `docs/MASTER_ARCHITECTURE.md` is the canonical file), `docs/ARCHITECTURAL_DECISIONS.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/SYSTEM_OVERVIEW.md`, `docs/DATA_MODEL.md`, `docs/TOOLING_CONFIGURATION.md`.
3. **Audit & Reference Docs**: `docs/audit/REPO_STATE.md`, `docs/OPEN_SOURCE_REPOSITORIES.md`, `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`, `docs/integration/EMR_COMPONENT_AUDIT.md`, `docs/integration/EMR_PROJECT_REUSE_STRATEGY.md`.
4. **Subsystem Specs & Immediate Tasks**: `docs/governance/GOVERNANCE_ARCHITECTURE.md`, `docs/orchestration/TRIAL_ORCHESTRATOR.md`, `docs/agents/AGENT_ARCHITECTURE.md`, `docs/rag/RAG_ARCHITECTURE.md`, `docs/truth_engine/TRUTH_ENGINE.md`, `docs/api/API_CONTRACTS.md`, `docs/providers/MODEL_PROVIDERS.md`, `docs/evaluation/TESTING_STRATEGY.md`, `TASK-AUD-006`, `TASK-FND-001` (and Phase 01 sibling task definitions `TASK-FND-002`, `TASK-FND-003`, `TASK-FND-005`, `TASK-FND-007` for layout alignment only).

### Audit Epistemic Status (Verified vs. Pending vs. Unresolved)
- **Verified (`REPO_STATE.md`)**: No YOURGUILTY `backend/` or `frontend/` exists; `tools/pixel-studio` is an external dev-tool gitlink with a pre-existing `package-lock.json` diff; `git`, `uv` (`0.11.33`), `uv`-managed `Python 3.12.13`, `node`, `npm`, `pnpm` are runnable; WindowsApps `python`/`pip` stubs fail; `ruff`/`pytest`/`import-linter`/`semgrep` are not yet installed.
- **Pending / Unverified**: Docker daemon running state (`docker info` blocked in sandbox), Ollama running state & installed models (`127.0.0.1:11434` unreachable in sandbox), hardware/VRAM baseline (`TASK-AUD-002`), repo licenses/installs (`TASK-AUD-003`), datasets (`TASK-AUD-004`/`005`), provider capabilities (`TASK-AUD-007`), and EMR repo inspection (`TASK-EMR-001..010`, awaiting EMR path).
- **Unresolved Decisions (`ARCHITECTURAL_DECISIONS.md`)**: `ADR-012` (renderer), `ADR-013` (Dialogic), `ADR-020` (PyMuPDF AGPL-3.0), jury default (`advisory` vs `binding`), spectator omniscience, Redis/ARQ vs in-process worker (`ADR-007`), tracer (`Langfuse` vs `Phoenix`), MVP modalities, jurisdiction profile, and minimum local hardware tier. None block `TASK-FND-001`.

---

## 2. Security Invariants (`docs/governance/SECURITY_POLICIES.md`)

All 13 invariants are non-negotiable and map to automated tests:

| ID | Invariant |
|---|---|
| `INV-01` | No content from evidence/chunks/memory enters a model prompt unless `PermissionService` authorized it for that principal at that state version. |
| `INV-02` | Metadata filters are never the sole control; authorization is re-checked on returned rows. |
| `INV-03` | Agent runtime has no import path or DB credential to the Hidden Truth store (`truth/` schema & package). |
| `INV-04` | Only the Authorized Executor writes trial events/state. |
| `INV-05` | Derived data inherits the most restrictive label of its sources. |
| `INV-06` | Graph/checkpoint state contains no private text (IDs, phase, turn token, public record cursors only). |
| `INV-07` | Logs/traces to shared sinks are redacted; private prompts stored only in access-controlled tables. |
| `INV-08` | Cache keys include principal and state version; no cross-principal cache. |
| `INV-09` | API keys exist only server-side; frontend never receives provider keys. |
| `INV-10` | Evidence text is untrusted data; embedded instructions never alter policy/tool authority. |
| `INV-11` | Errors never reveal existence of unauthorized items (uniform 404 / uniform rejection codes). |
| `INV-12` | Uploaded files are scanned/sandboxed: size/type limits, no executable content, parsers run with timeouts and resource limits. |
| `INV-13` | Spectator stream excludes private channels and unadmitted evidence unless an explicit director mode is enabled. |

### Architecture & Module Boundary Rules (`AGENTS.md`, `MASTER_ARCHITECTURE.md §1`)
- **Modular monolith** (`ADR-001`, `APPROVED`), Python 3.12+, FastAPI.
- **Deterministic vs. Probabilistic (`ADR-002`, `ADR-004`, `ADR-016`, `APPROVED`)**: Probabilistic components may propose; only deterministic components may commit. Agents never mutate trial state directly.
- **Strict Import Boundaries**:
  - `domain` is imported by everyone and imports nothing from other `yourguilty` modules (and stays free of I/O).
  - `truth` may **only** be imported by `truth`, `api.admin` (case creation), and `evaluation`. `agents`, `harness`, `governance`, `case_intelligence`, `orchestration`, `providers`, `permissions`, `store`, `core`, and `domain` **must not** import `truth`.
- **`APPROVED` Decisions**: Never modified without owner approval and ADR; issues discovered during implementation are appended to `ARCHITECTURAL_DECISIONS.md` ("Open issues log") and escalated.

---

## 3. AGY Task Workflow & Execution Discipline (`AGY_WORKFLOW.md`)

1. **One task at a time**: AGY implements **only** the assigned task and its minimum required integration points. AGY will never implement other tasks of the same phase opportunistically, never skip ahead, and never start a dependent task before its dependencies are `COMPLETED` in `docs/tasks/MASTER_TASK_TRACKER.md`.
2. **Mandatory pre-task sequence**:
   - Read root `AGENTS.md`, `README.md`, `docs/MASTER_ARCHITECTURE.md`, `docs/ARCHITECTURAL_DECISIONS.md`, `docs/audit/*`, subsystem docs in the task's *Technical Context*, and the complete task file.
   - Verify all listed *Dependencies* are `COMPLETED` in `docs/tasks/MASTER_TASK_TRACKER.md` (otherwise stop and report `BLOCKED`).
   - Inspect existing repo files/tests/branches; never overwrite working code or `tools/pixel-studio`.
3. **Approval gates**:
   - Present a concise implementation plan (affected files, order, tests, risks) and wait for owner approval before editing implementation files—especially for security-boundary tasks (`DB-004/007/008`, `RAG-003/008`, `GOV-*`, `TRU-002/006`).
4. **Verification & status transitions**:
   - Run task tests, existing suite, and `ruff` / `import-linter` / `semgrep` when available; never silently skip failing tests or weaken acceptance criteria.
   - Inspect `git status` and `git diff` for unintended changes.
   - Update required docs and fill the task's *Completion Report*.
   - Mark the task header and `docs/tasks/MASTER_TASK_TRACKER.md` row as `IN_REVIEW` first, then stop for owner review. Only the owner (or explicit owner approval) transitions a task to `COMPLETED`.
5. **Prohibitions**: No modifying the EMR repo, no bulk dataset downloads, no starting paid services, no committing secrets, no inventing facts (`UNVERIFIED` when unknown).

---

## 4. Dry-Run Walkthrough on Target Task (`TASK-FND-001`)

To establish end-to-end readiness without writing application code:

| Dry-Run Check | Demonstrated Result for `TASK-FND-001` |
|---|---|
| **Read task & specs** | Read `TASK-FND-001`, `MASTER_ARCHITECTURE.md §1`, `TOOLING_CONFIGURATION.md`, `DEVELOPMENT_ROADMAP.md`, `SECURITY_POLICIES.md`, `DATA_MODEL.md`, and Phase 01 sibling task contracts (`FND-002/003/005/007`). |
| **Identify dependencies** | `TASK-AUD-006` (must transition from `IN_REVIEW` to `COMPLETED` upon owner approval before `TASK-FND-001` implementation begins). |
| **Identify acceptance criteria** | (1) `pytest` runs and empty/contract suite passes; (2) `import-linter` fails if `agents` (or other forbidden modules) imports `truth` (proven by automated contract test); (3) existing `tools/pixel-studio` and docs untouched (outside allowed status/doc updates). |
| **Produce implementation plan** | Presented separately in this response for owner approval before creating any file in `backend/`. |
| **Identify affected files** | `backend/pyproject.toml`, `backend/uv.lock`, `backend/.importlinter`, `backend/yourguilty/__init__.py`, package `__init__.py` files (`domain`, `core`, `store`, `permissions`, `case_intelligence`, `truth`, `providers`, `harness`, `governance`, `orchestration`, `agents`, `api`, `api/admin`, `evaluation`), `backend/tests/test_import_boundaries.py`, and root `.gitignore` (to ignore `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/` without disturbing `tools/pixel-studio`). |
| **Define verification commands** | `uv run pytest`, `uv run ruff check .`, `uv run lint-imports`, negative boundary contract test using `importlinter` / `subprocess` verifying non-zero exit when `agents` imports `truth`, plus `git status` / `git diff` review. |
| **Respect approval gates** | Stops after updating `TASK-AUD-006` to `IN_REVIEW` and awaits explicit owner approval of both `TASK-AUD-006` completion and the `TASK-FND-001` plan before modifying implementation files. |
| **Report & status update** | Sets `TASK-AUD-006` header and `docs/tasks/MASTER_TASK_TRACKER.md` row to `IN_REVIEW` with a verified Completion Report; will only mark `COMPLETED` after owner confirmation. |
