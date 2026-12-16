# Tooling Configuration

Nothing is "approved" merely because it is listed. Install per phase only (see tasks). Categories matter: Python package ≠ runtime service ≠ CLI ≠ MCP server ≠ agent skill ≠ dev tool.

Verified **2026-12-16** in TASK-AUD-003. Versions below are the latest checked from PyPI, npm, GitHub releases, or the project's official download page; nothing was installed by this audit. `UNVERIFIED` means not checked or the check failed.

## Classification

| Item | Type | Phase installed | Status | Verified version / note |
|---|---|---|---|---|
| FastAPI, Pydantic v2, SQLAlchemy/SQLModel, Alembic | Python packages | 01–02 | PROPOSED | Project dependencies; versions not rechecked in AUD-003 |
| PostgreSQL | Runtime service (Docker) | 02 | PROPOSED | Local `yourguilty-postgres` container; separate truth role |
| Qdrant | Runtime service (Docker or native Windows zip) | 04 | PROPOSED | Server `1.20.4`; Python client `1.20.1` |
| Redis + ARQ/Celery | Runtime service + package | only if ADR-007 changes | DEFERRED | Do not add pre-emptively |
| LangGraph (+ checkpointer) | Python package | 08 | APPROVED (framework) | `1.3.3`; Python >= 3.11 |
| sentence-transformers / FlagEmbedding for BGE-M3 | Python package + model weights | 04 | PROPOSED | FlagEmbedding `1.4.2`; BGE-M3 weights MIT; BGE Reranker v2-M3 weights Apache-2.0 |
| PyMuPDF | Python package (AGPL-3.0) | 03 | UNDER EVALUATION (ADR-020) | `2.2`; commercial license alternative; AGPL network-use obligations |
| Docling | Python package | 03 | UNDER EVALUATION | `2.159.0`; MIT code; default models CDLA-Permissive-2.0/Apache-2.0; Windows supported |
| Tesseract | CLI/system binary | 03 | PROPOSED (MVP OCR) | `5.5.5`; Windows installer from UB Mannheim; `tessdata` separate |
| PaddleOCR | Python package | 03 | UNDER EVALUATION | `3.8.0`; PaddlePaddle or another inference engine; model weights `UNVERIFIED` |
| FFmpeg | CLI tool | 03 (POST_MVP) | PROPOSED | `9.1`; LGPL-2.1+ default; GPL if GPL parts enabled |
| faster-whisper | Python package | 03 (POST_MVP) | PROPOSED | `1.2.1`; CTranslate2/PyAV; checked model weights MIT |
| pyannote.audio | Python package | 03 (POST_MVP) | OPTIONAL | `4.2.0`; MIT code; gated models MIT; Hugging Face token required |
| llama.cpp `llama-server` | Runtime process (OpenAI-compatible server) | 06 | PROPOSED | `v1.1.1`; build from source; no official binary assets |
| NetworkX | Python package | 04 (POST_MVP) | DEFERRED | `3.7`; Python >= 3.12 |
| React, Vite, TypeScript, Tailwind, Framer Motion | npm packages | 11 | PROPOSED | Not rechecked in AUD-003 |
| Playwright | npm package + browsers | 11/13 | PROPOSED | `1.66.0`; Node >= 20; Apache-2.0 |
| Godot 4 / Dialogic / PixiJS | engine / plugin / npm package | 12 | UNDER EVALUATION | Godot `4.8-stable`; Dialogic `2.0-alpha-20`; PixiJS `8.23.0` |
| Pixel Studio | dev tool (asset authoring) | 12 | OPTIONAL | Version/license not rechecked; do not modify `tools/pixel-studio` |
| Pytest, Ruff, import-linter | dev packages | 01 | APPROVED | Current project toolchain |
| Promptfoo | Node CLI (dev) | 13 | PROPOSED | `0.128.0`; Node 22.22.2+, 24.15+, or 26+ |
| DeepEval / Ragas | Python eval packages | 13 | OPTIONAL (pick one first) | DeepEval `4.3.7` (Python >= 3.10, < 4.0); Ragas `0.4.4` (Python >= 3.9) |
| Langfuse / Phoenix | Runtime services (tracing) | 13 | UNDER EVALUATION (pick one) | Langfuse server `v4.99.0` (MIT core + Enterprise `ee`); Phoenix `23.0.0` (Elastic License 2.0) |
| Semgrep | CLI (dev/CI) | 01 (CI) | PROPOSED | `1.189.0`; LGPL-2.1-or-later; Windows beta; registry rules separate |
| Gitleaks | CLI (dev/CI) | 01 (CI) | PROPOSED | `v8.30.1`; MIT; official Windows zip |

## Minimal initial selection

Pytest + Ruff + import-linter + Semgrep + Gitleaks in CI (phase 01); **one** tracer; Promptfoo for prompt regression; add DeepEval **or** Ragas only when TASK-TST-007/008 start. Do not stand up Langfuse, Phoenix, Ragas, and DeepEval together. Do not install Qdrant, Docling, PaddleOCR, FFmpeg, faster-whisper, or pyannote.audio before the phase task that needs it; this audit downloaded no model or dataset.

## License and cost cautions

- **PyMuPDF** is AGPL-3.0 (or a paid Artifex license). Network-service use triggers AGPL source-offer obligations; prefer a permissive parser unless AGPL is acceptable.
- **Phoenix** is Elastic License 2.0, not OSI open source; do not offer it as a managed service.
- **Langfuse** core is MIT, but `ee/` directories require the Langfuse Enterprise License.
- **FFmpeg** license depends on build flags; verify whether a Windows build is LGPL or GPL before redistribution.
- **Semgrep registry rules** may carry separate licenses; check each ruleset.
- **PaddleOCR model weights** are not covered by the Apache-2.0 code license until individually checked.
- **Open India Law** relicensed on 2026-12-15; see `DATASETS_AND_KNOWLEDGE_SOURCES.md` before any ingestion.

## MCP servers and agent skills

These are developer-assistant tools, not product dependencies. **The product must run without any MCP server.** The project configuration keeps five servers:

| Server | Type | Purpose | Auth / configuration | Product dependency? |
|---|---|---|---|---|
| Context7 | Remote | Library documentation lookup | `CONTEXT7_API_KEY` server-side | No |
| GitHub | Remote | Repository, issue, and PR operations | `GITHUB_PERSONAL_ACCESS_TOKEN`; rotate any exposed token before authenticated use | No |
| Sequential Thinking | Local (`npx`) | Structured multi-step reasoning | None | No |
| Playwright | Local (`npx @playwright/mcp@latest`) | Browser automation and UI checks | None | No |
| PostgreSQL Toolbox | Local (`npx @toolbox-sdk/server --prebuilt=postgres --stdio`) | Read-only inspection of the local `yourguilty` database | `POSTGRES_*`; role `readonly_eval`; never privileged or EMR credentials | No |

Developer-assistant skills live under `.opencode/skills/`; they are workflow guidance, not runtime code. Do not add an MCP server or skill as a hidden product dependency.

## Environment variables (server-side only)

`DATABASE_URL`, `QDRANT_URL`, `GROQ_API_KEY`, `XAI_API_KEY`, `LOCAL_LLM_BASE_URL`, `HF_TOKEN` (gated datasets/models), `TRUTH_DATABASE_URL` (separate role), and `POSTGRES_*` (local Toolbox only). Keys never reach the frontend; `.env` is git-ignored; `.env.example` is committed with no values. Never commit the service environment or print secret values in logs.
