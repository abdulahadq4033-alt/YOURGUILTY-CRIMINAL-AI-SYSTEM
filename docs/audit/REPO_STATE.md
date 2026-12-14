# Repository & Development Tooling State (`TASK-AUD-001`)

Audit Date: 2026-12-13  
Branch / Commit: `main` @ `a9ee300` (`a9ee3000c3795310da6cbec81451c9c2e4aeef6a`)  
Remote: `origin` → `https://github.com/abdulahadq4033-alt/YOURGUILTY-CRIMINAL-AI-SYSTEM.git`  
Audit Mode: Read-only inspection (no application code created, no dependencies installed, no models or datasets downloaded, no paid services started, no modifications to `tools/pixel-studio` or any external EMR repository).

---

## 1. Existing Frontend & Backend Implementation Status

- **YOURGUILTY Backend (`backend/`, `backend/yourguilty/`)**: **None exists.** No Python package, `pyproject.toml`, FastAPI app, database migrations, or `tests/` directory exist in the repository.
- **YOURGUILTY Frontend (`frontend/`)**: **None exists.** No React/Vite or Godot courtroom frontend code exists in the repository.
- **Embedded Dev Tool (`tools/pixel-studio/`)**: Contains a standalone Next.js/TypeScript + Python asset-authoring repository (`alanfrigo/pixel-studio` v0.1.0, MIT license, gitlink `160000 cd5a9ca4e07669ab8090c396f50ce6d1d9761a95`). Per `docs/OPEN_SOURCE_REPOSITORIES.md` and `docs/TOOLING_CONFIGURATION.md`, Pixel Studio is an optional Phase 12 asset-authoring dev tool and **not** the YOURGUILTY frontend or backend.

---

## 2. Current Directory & File Inventory

### 2.1 Top-level repository layout
| Path | Type | Purpose / Notes | Preserve? |
|---|---|---|---|
| `AGENTS.md` | File | AGY hard rules and mandatory reading order | Yes |
| `README.md` | File | Root documentation overview (SHA256 identical to `docs/README.md`) | Yes |
| `MASTER_TASK_TRACKER.md` | File | Root copy of task tracker (SHA256 identical to `docs/tasks/MASTER_TASK_TRACKER.md`) | Yes (keep untouched unless designated a maintained mirror) |
| `skills-lock.json` | File | Locks `pixel-studio` skill to `alanfrigo/pixel-studio` @ `cd5a9ca4e07669ab8090c396f50ce6d1d9761a95` | Yes |
| `docs/` | Directory | Technical specification, ADRs, roadmap, and 186 task files across 14 phases | Yes |
| `skills/pixel-studio/` | Directory | Local `pixel-studio` skill definition and references | Yes |
| `.agents/skills/pixel-studio/` | Directory | Agent skill mirror for `pixel-studio` | Yes |
| `.aider-desk/skills/pixel-studio/` | Directory | Aider Desk skill mirror for `pixel-studio` | Yes |
| `.claude/skills/pixel-studio/` | Directory | Claude skill mirror for `pixel-studio` | Yes |
| `data/skills/pixel-studio/` | Directory | Additional `pixel-studio` skill mirror (no case datasets inside `data/`) | Yes |
| `tools/pixel-studio/` | Gitlink (`160000`) | External Pixel Studio repo (`node_modules/` present; `python/.venv/` absent; pre-existing unstaged diff in `package-lock.json`) | Yes (do not modify) |

### 2.2 `docs/` subsystem breakdown
- Top-level docs (9): `ARCHITECTURAL_DECISIONS.md`, `DATASETS_AND_KNOWLEDGE_SOURCES.md`, `DATA_MODEL.md`, `DEVELOPMENT_ROADMAP.md`, `MASTER_ARCHITECTURE.md`, `OPEN_SOURCE_REPOSITORIES.md`, `README.md`, `SYSTEM_OVERVIEW.md`, `TOOLING_CONFIGURATION.md`.
- Subfolders (11): `agents/` (9 files), `api/` (2 files), `evaluation/` (3 files), `frontend/` (3 files), `governance/` (4 files), `integration/` (4 files), `orchestration/` (3 files), `providers/` (1 file), `rag/` (6 files), `tasks/` (18 items: README, AGY_WORKFLOW, DEPENDENCY_GRAPH, MASTER_TASK_TRACKER, and 14 `phase-*` folders), `truth_engine/` (3 files).
- `docs/audit/` did not exist prior to this task (`REPO_STATE.md` is the first file created here).

### 2.3 Expected architecture paths not yet present
- `backend/yourguilty/` (`domain`, `api`, `core`, `store`, `permissions`, `case_intelligence`, `truth`, `harness`, `providers`, `governance`, `orchestration`, `agents`)
- `frontend/` (`frontend/courtroom/`)
- `tests/`, `cases/`
- `pyproject.toml`, root `package.json`, `docker-compose.yml`, `.gitignore`, `.gitmodules`, `.env`, `.env.example`

---

## 3. Development Tools, Runtimes & Environment Verification

### 3.1 Installed & runnable
| Tool | Version / Location | Status & Notes |
|---|---|---|
| `git` | `2.55.0.windows.5` (`C:\Program Files\Git\cmd\git.exe`) | Installed & working |
| `uv` | `0.11.33` (`C:\Users\Abdul Ahad Q\.local\bin\uv.exe`) | Installed & working |
| Python (via `uv`) | `CPython 3.12.13` (`C:\Users\Abdul Ahad Q\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\python.exe`) | Installed & runnable; only `pip 26.1.2` installed (no project `.venv` or YOURGUILTY packages) |
| `node` | `v25.6.1` (`C:\Program Files\nodejs\node.exe`) | Installed & working |
| `npm` | `11.9.0` (`C:\Program Files\nodejs\npm.ps1`) | Installed & working |
| `pnpm` | `12.4.2` (`C:\Users\Abdul Ahad Q\AppData\Roaming\npm\pnpm.ps1`) | Installed & working |
| `npx` | `C:\Program Files\nodejs\npx.ps1` | Installed & working |
| `code` | `C:\Users\Abdul Ahad Q\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd` | Present on `PATH` |

### 3.2 Installed with caveats / environment limitations
| Tool | Observed Location / Version | Limitation / Caveat |
|---|---|---|
| `docker` CLI | `29.6.2`, build `dfc4efb` (`C:\Program Files\Docker\Docker\resources\bin\docker.exe`) | CLI installed; `docker info` failed in sandbox (`open C:\Users\Abdul Ahad Q\.docker\config.json: Access is denied`), so Docker daemon running state is **UNVERIFIED** due to sandbox restriction |
| `ollama` CLI | Client `0.40.22` (`C:\Users\Abdul Ahad Q\AppData\Local\Programs\Ollama\ollama.exe`) | CLI installed; `ollama list` failed to connect to `127.0.0.1:11434` (service not running or blocked by sandbox). Installed models: **UNVERIFIED** (no models pulled or installed during audit) |
| WindowsApps `python.exe` / `pip.exe` | `C:\Users\Abdul Ahad Q\AppData\Local\Microsoft\WindowsApps\{python,pip}.exe` | Windows Store alias stubs fail with `The file cannot be accessed by the system`. Use `uv` / `uv`-managed Python 3.12.13 instead |
| `rg` | `Get-Command rg` threw `UnauthorizedAccessException` (`Access is denied`) | Availability on `PATH` **UNVERIFIED** from PowerShell `Get-Command` |

### 3.3 Not installed / unavailable
- **Python dev & CI CLIs**: `py`, `poetry`, `ruff`, `pytest`, `import-linter`, `semgrep` — **NOT_FOUND** on `PATH` (to be installed in project `.venv` via `uv` in Phase 01).
- **Document/media/OCR/LLM runtime binaries**: `tesseract`, `ffmpeg`, `godot`, `llama-server`, `psql`, `qdrant` — **NOT_FOUND** on `PATH`.
- **Node eval/test global CLIs**: `promptfoo`, `playwright` — **NOT_FOUND** globally on `PATH` (`playwright` test runner is present locally inside `tools/pixel-studio/node_modules/` only, not for YOURGUILTY).
- **YOURGUILTY Python packages**: `fastapi`, `pydantic`, `sqlalchemy`, `alembic`, `langgraph`, `qdrant-client`, `sentence-transformers`, `FlagEmbedding`, `deepeval`, `ragas`, etc. — **not installed**.
- **EMR source repository (`EMR-RAG-Medical-Document-Intelligence`)**: Local path not provided (**awaiting owner input** for `TASK-EMR-001`).

### 3.4 Unconfigured environment variables
- None of the server-side variables listed in `docs/TOOLING_CONFIGURATION.md` (`DATABASE_URL`, `TRUTH_DATABASE_URL`, `QDRANT_URL`, `GROQ_API_KEY`, `XAI_API_KEY`, `LOCAL_LLM_BASE_URL`, `HF_TOKEN`) are set in the shell environment, and neither `.env` nor `.env.example` exists.

---

## 4. AGY MCP Servers & Agent Skills Inventory

Per `docs/TOOLING_CONFIGURATION.md`, MCP servers and agent skills are developer-assistant tooling only; YOURGUILTY must run without any MCP server.

### 4.1 MCP servers
| MCP Server | Status | Details |
|---|---|---|
| `context7` | **Installed & loaded in session** | Active (`resolve-library-id`, `query-docs`) |
| `github` | **Installed & loaded in session** | Active (lazy-loaded tools available) |
| `playwright` | **Installed & loaded in session** | Active (lazy-loaded browser tools available) |
| `sequential-thinking` | **Installed & loaded in session** | Active (`sequentialthinking` lazy-loaded) |
| `toolbox-postgres` | **Present on disk, not loaded in session** | Directory exists at `~\.gemini\antigravity-cli\mcp\toolbox-postgres`, not exposed in active session `<mcp_servers>` |
| Qdrant / Langfuse / Phoenix / custom MCP | **Not installed** | Not present |

### 4.2 Agent skills
| Skill | Scope & Status | Location |
|---|---|---|
| `pixel-studio` | **Installed (workspace)** | `.agents/skills/pixel-studio` (also mirrored in `skills/`, `.aider-desk/`, `.claude/`, `data/skills/`; locked in `skills-lock.json`) |
| `find-skills` | **Installed (user global)** | `~\.agents\skills\find-skills\SKILL.md` |
| `agy-customizations`, `antigravity_guide`, `conversations`, `run-workflow`, `swarm_monitor`, `swarm_pane` | **Installed & exposed (AGY built-in)** | `~\.gemini\antigravity-cli\builtin\skills\` |
| `automation`, `document_deliverables`, `generative_ui`, `mcp-app-development`, `migrate-agent-settings`, `migrate-workflows`, `native_swarm`, `native_swarm_coordination`, `native_swarm_sizing`, `permissioned-github`, `plugin`, `swarm_narrator`, `theme`, `ui-plugin-navigation` | **Present on disk (AGY built-in, not in active `<skills>` prompt list)** | `~\.gemini\antigravity-cli\builtin\skills\` |

---

## 5. Gaps Between Repository and Documented Architecture

1. **No application code yet (expected before Phase 01)**: None of the modular monolith packages (`backend/yourguilty/*`), `frontend/`, `tests/`, `cases/`, `docker-compose.yml`, `.env.example`, or root `.gitignore` exist yet.
2. **Duplicate root `README.md` and `MASTER_TASK_TRACKER.md`**: Both exist at repository root and are byte-identical to `docs/README.md` and `docs/tasks/MASTER_TASK_TRACKER.md`. Because `AGENTS.md` designates `docs/tasks/MASTER_TASK_TRACKER.md` as canonical and there is no sync mechanism, root `MASTER_TASK_TRACKER.md` risks drifting unless removed or explicitly maintained as a mirror.
3. **Submodule metadata & dirty state on `tools/pixel-studio`**: `tools/pixel-studio` is committed as a gitlink (`160000`) without a root `.gitmodules` file, and currently has a pre-existing unstaged change in `tools/pixel-studio/package-lock.json` (`1 insertion, 120 deletions`).
4. **Missing root `LICENSE`**: Commit `eb1ce73` created a root `LICENSE` file, and commit `a9ee300` deleted it.
5. **Broken WindowsApps `python`/`pip` stubs**: Any Phase 01+ script invoking bare `python` or `pip` on `PATH` will hit the failing WindowsApps alias unless run through `uv run` / `.venv` or `PATH` is adjusted.
6. **Hardware / GPU & daemon baseline deferred to `TASK-AUD-002`**: CPU/RAM/VRAM, Docker daemon health (outside sandbox), and Ollama model runtime availability remain to be verified in `TASK-AUD-002` (once `TASK-AUD-001` is approved as `COMPLETED`).

---

## 6. Spec Cross-Check (`TASK-AUD-001` Documentation Updates)

- `docs/OPEN_SOURCE_REPOSITORIES.md`: Consistent — lists `alanfrigo/pixel-studio` as MIT / Dev tool / OPTIONAL and marks runtime install requirements `UNVERIFIED` pending `TASK-AUD-003`.
- `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`: Consistent — states no dataset has been downloaded (`data/` only contains a `skills/pixel-studio` mirror).
- `docs/integration/EMR_COMPONENT_AUDIT.md`: Consistent — status is `BLOCKED — awaiting EMR repository path`, matching current repo state.
