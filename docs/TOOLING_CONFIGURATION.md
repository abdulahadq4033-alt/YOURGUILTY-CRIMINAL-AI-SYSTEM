# Tooling Configuration

Nothing is "approved" merely because it is listed. Install per phase only (see tasks). Categories matter: Python package ≠ runtime service ≠ CLI ≠ MCP server ≠ agent skill ≠ dev tool.

## Classification
| Item | Type | Phase installed | Status |
|---|---|---|---|
| FastAPI, Pydantic v2, SQLAlchemy/SQLModel, Alembic | Python packages | 01–02 | PROPOSED |
| PostgreSQL | Runtime service (Docker) | 02 | PROPOSED |
| Qdrant | Runtime service (Docker) | 04 | PROPOSED |
| Redis + ARQ/Celery | Runtime service + package | only if ADR-007 changes | DEFERRED |
| LangGraph (+ checkpointer postgres/sqlite saver) | Python package | 08 | APPROVED (framework) |
| sentence-transformers / FlagEmbedding for BGE-M3 | Python package + model weights | 04 | PROPOSED |
| PyMuPDF | Python package (AGPL-3.0) | 03 | UNDER EVALUATION (ADR-020) |
| Docling | Python package | 03 | UNDER EVALUATION |
| Tesseract | CLI/system binary | 03 | PROPOSED (MVP OCR) |
| PaddleOCR | Python package | 03 | UNDER EVALUATION |
| FFmpeg | CLI tool | 03 (POST_MVP) | PROPOSED |
| faster-whisper | Python package | 03 (POST_MVP) | PROPOSED |
| llama.cpp `llama-server` | Runtime process (OpenAI-compatible server) | 06 | PROPOSED |
| NetworkX | Python package | 04 (POST_MVP) | DEFERRED |
| React, Vite, TypeScript, Tailwind, Framer Motion | npm packages | 11 | PROPOSED |
| Playwright | npm package + browsers | 11/13 | PROPOSED |
| Godot 4 / Dialogic / PixiJS | engine / plugin / npm package | 12 | UNDER EVALUATION |
| Pixel Studio | dev tool (asset authoring) | 12 | OPTIONAL |
| Pytest, Ruff, import-linter | dev packages | 01 | APPROVED |
| Promptfoo | Node CLI (dev) | 13 | PROPOSED |
| DeepEval / Ragas | Python eval packages | 13 | OPTIONAL (pick one first) |
| Langfuse / Phoenix | Runtime services (tracing) | 13 | UNDER EVALUATION (pick one) |
| Semgrep | CLI (dev/CI) | 01 (CI) | PROPOSED |

## Minimal initial selection
Pytest + Ruff + import-linter + Semgrep (CI) in phase 01; **one** tracer; Promptfoo for prompt regression; add DeepEval **or** Ragas only when TASK-TST-007/008 start. Do not stand up Langfuse, Phoenix, Ragas and DeepEval together.

## MCP servers and agent skills
These are developer-assistant tooling, not product dependencies. Candidates (`UNVERIFIED`, confirm in TASK-AUD-001): GitHub MCP, Context7, Playwright MCP. The product must run without any MCP server.

## Environment variables (server-side only)
`DATABASE_URL`, `QDRANT_URL`, `GROQ_API_KEY`, `XAI_API_KEY`, `LOCAL_LLM_BASE_URL`, `HF_TOKEN` (gated datasets/models), `TRUTH_DATABASE_URL` (separate role). Keys never reach the frontend; `.env` is git-ignored; `.env.example` is committed with no values.
