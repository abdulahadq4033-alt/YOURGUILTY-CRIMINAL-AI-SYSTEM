# TASK-AUD-002: Verify hardware and toolchain baseline

Status: COMPLETED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Measure what the dev machine can run (Python 3.12, Node, Docker, FFmpeg, Tesseract, GPU/VRAM, RAM, disk) and what BGE-M3, the reranker and a local LLM actually need.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. Run version checks for each tool
2. Read model cards for BGE-M3 and BGE Reranker v2-M3 memory needs; mark unknowns
3. Test loading each model on CPU, and GPU if present, recording peak RAM/VRAM
4. Write docs/audit/ENVIRONMENT.md with a go/no-go table per component

## Expected Files / Modules
docs/audit/ENVIRONMENT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Every tool has a verified version or MISSING
- [x] Each model has measured memory and load time or UNVERIFIED with reason
- [x] Recommendation for sequential vs concurrent model loading

## Testing Requirements
Reproducible command list included in the report. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report

Implemented the hardware and toolchain baseline for TASK-AUD-002 with read-only probes and wrote `docs/audit/ENVIRONMENT.md`. No dependency, model weight, or dataset was installed or downloaded; the EMR repository was not inspected or modified.

Measured: Windows 11 `10.0.26300` on an AMD Ryzen 5 7535HS (6C/12T), 15.32 GiB RAM, NVIDIA RTX 3050 Laptop GPU with 4,096 MiB VRAM (driver 610.91, CUDA UMD 13.3, no `nvcc`), and 40.4 GB free on `C:`. Toolchain verified: `git` 2.55.0, `uv` 0.11.33, project CPython 3.12.13, `pytest` 9.2.0, `ruff` 0.17.7, `import-linter` 2.17, Node 25.6.1, npm 11.9.0, pnpm 12.4.2, Docker CLI/daemon 29.6.2 (12 CPUs, 7.419 GiB VM), Ollama 0.40.22 with `medgemma2:e4b-q4_K_M` 6.6 GB, `qwen3:8b` 5.2 GB, and `qwen2.5-coder:7b-instruct` 4.7 GB. Services verified: PostgreSQL 16.16 on `127.0.0.1:5434`, Qdrant 1.20.3 on `127.0.0.1:6333` (`/healthz` 200). Missing binaries: FFmpeg, Tesseract, `psql`, Semgrep, Promptfoo, Playwright CLI, `llama-server`.

Model memory: verified `BAAI/bge-m3` weights at 2,271,145,830 bytes (568M parameters, 8192-token limit) and `BAAI/bge-reranker-v2-m3` at 567,755,777 F32 parameters / 2,271,071,852 bytes. Derived 2.12 GiB fp32 and ~1.06 GiB fp16 weights each, with estimated peaks of 4–6 GiB RAM for CPU fp32 BGE-M3 at 512 tokens, 2.5–3.5 GiB VRAM for GPU fp16, >4 GiB VRAM at 8192 tokens, and 2–3 GiB VRAM for the reranker. Measured load time and true peak memory remain `UNVERIFIED` because torch/FlagEmbedding are absent and installing them plus ~2.3 GB of weights per model would violate the task's no-large-install constraint; exact deferred commands are in §7 of the report.

Recommendation: sequential model loading. On the 4 GiB GPU, never co-reside BGE-M3 and the reranker; embed in fp16 with `max_length` 512–1024, unload, then rerank on CPU (preferred) or reload the reranker on GPU. Long 8192-token inputs should use CPU or be chunked. The three installed 7B–8B Q4 Ollama models do not fit VRAM and are CPU/partial-offload only.

Files changed: `docs/audit/ENVIRONMENT.md` (new), this task file, and `docs/tasks/MASTER_TASK_TRACKER.md`. `docs/OPEN_SOURCE_REPOSITORIES.md`, `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`, and `docs/integration/EMR_COMPONENT_AUDIT.md` needed no edits: the Qdrant `1.20.3` pin versus upstream `1.20.4` is an environment fact, no dataset was downloaded, and the EMR source path is still unavailable.

Verification: Markdown table column-consistency check passed with zero issues; `git diff --check` passed; secret-pattern scan found no tokens; GPU, Docker VM, and Qdrant health values were re-queried and matched the report (`4096 MiB`, `12` CPUs / `7,965,659,136` bytes, Qdrant `1.20.3`). Reproducible commands are embedded in the report, satisfying the task's testing requirement.

Deviations: step 3's model-load test was not executed for the constraint reason above and is recorded as `UNVERIFIED`. Ollama model sizes were read from `ollama list` but no model was loaded or benchmarked. The machine was under severe memory pressure (0.72 GiB physical free, 0.90 GiB commit free, 8.1 GiB visible working sets), so no timing benchmark would have been meaningful; a clean boot is required before Phase 04 measurements.

Open issues: memory pressure with an unidentified commit-charge consumer; BGE load timings deferred to Phase 04; Node 25.6.1 is outside Promptfoo's supported range and must be changed before Phase 13; 7B–8B Q4 local models cannot fully fit the 4 GiB GPU; 40.4 GB disk headroom is tight for large corpora; four `emr-*` containers are running but the EMR source path remains unknown, so `TASK-EMR-001` is not unblocked.
