# TASK-AUD-003: Verify licenses, versions and install needs of listed repositories

Status: COMPLETED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Replace UNVERIFIED entries in OPEN_SOURCE_REPOSITORIES.md with checked facts for repos adopted in the MVP.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. For each repo check LICENSE, latest release, install method, dependencies from official docs
2. Check model-weight licenses for BGE-M3 and BGE Reranker v2-M3
3. Update the table; keep UNVERIFIED where checks fail

## Expected Files / Modules
docs/OPEN_SOURCE_REPOSITORIES.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Each MVP repo has license, version checked date, install requirement
- [x] No fabricated values; unknowns remain UNVERIFIED
- [x] Commercial-use notes cite the license text

## Testing Requirements
Reviewer spot-checks 3 entries against source. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report

Implemented the repository/tool verification for TASK-AUD-003 using primary sources: GitHub API metadata and latest releases, raw LICENSE files, PyPI/npm metadata, Hugging Face model/dataset APIs, and official installation docs. No repository was cloned and no dependency, dataset, or model weight was downloaded or installed.

Verified for the MVP/near-term list: Qdrant `1.20.4` (Apache-2.0), Docling `2.159.0` (MIT; default models CDLA-Permissive-2.0/Apache-2.0), PaddleOCR `3.8.0` (Apache-2.0 code; model weights `UNVERIFIED`), Langfuse server `v4.99.0` (MIT core + Enterprise `ee`), FFmpeg `9.1` (LGPL-2.1+ default, GPL build-dependent), faster-whisper `1.2.1` (MIT; checked model weights MIT), NetworkX `3.7` (BSD-3-Clause), Promptfoo `0.128.0` (MIT), DeepEval `4.3.7` and Ragas `0.4.4` (Apache-2.0), Semgrep `1.189.0` (LGPL-2.1-or-later), Gitleaks `v8.30.1` (MIT), pyannote.audio `4.2.0` (MIT; gated models MIT), and OpenNyAI `0.0.15` (MIT; datasets/models separately licensed). Also verified LangGraph `1.3.3`, Phoenix `23.0.0` (Elastic License 2.0), PyMuPDF `2.2` (AGPL-3.0 or commercial), FlagEmbedding `1.4.2` with BGE-M3 weights MIT and BGE Reranker v2-M3 weights Apache-2.0, llama.cpp `v1.1.1`, Tesseract `5.5.5`, Godot `4.8-stable`, Dialogic `2.0-alpha-20`, PixiJS `8.23.0`, and Playwright `1.66.0`.

Updated `docs/OPEN_SOURCE_REPOSITORIES.md` with license, checked date, latest version, install requirements, Windows support, status, commercial-use notes, and integration notes. Updated `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md` with OpenNyAI, Kanoon.dev, India Code, ILDC, and the corrected Open India Law license; added the unresolved "Indian Case Law Toolkit" entry. Updated `docs/TOOLING_CONFIGURATION.md` with verified versions, Gitleaks/pyannote/OpenNyAI, the five MCP servers, and license cautions. Appended the Open India Law relicensing issue to `docs/ARCHITECTURAL_DECISIONS.md`.

Files changed: `docs/OPEN_SOURCE_REPOSITORIES.md`, `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`, `docs/TOOLING_CONFIGURATION.md`, `docs/ARCHITECTURAL_DECISIONS.md`, this task file, and `docs/tasks/MASTER_TASK_TRACKER.md`.

Verification: Markdown table column-consistency checks passed for all three updated docs; `git diff --check` passed (only Git's LF/CRLF warnings). Spot-checked four entries against primary sources: Qdrant license Apache-2.0, BGE-M3 model-card license MIT, Gitleaks latest release `v8.30.1`, and the Open India Law data license text (Open India Law Data License 1.0, "Competing Product", effective 15 December 2026). No application code changed; the task's testing requirement is the source spot-check, which passed.

Deviations: Open India Law relicensed on 2026-12-15, so the prior CC-BY-4.0 statement was corrected to PolyForm Shield 1.0.0 (code) and the Open India Law Data License 1.0 (data); RAG-018 is flagged for license review. PaddleOCR model weights, OpenNyAI `InLegalSegmentation`, several Windows-support cells, and some optional presentation dependencies remain `UNVERIFIED`. `docs/integration/EMR_COMPONENT_AUDIT.md` was not changed because the EMR repository is still unavailable and no EMR behavior was assessed.

Open issues: RAG-018 must not ship Open India Law until counsel confirms YOURGUILTY is not a "Competing Product"; India Code bulk reuse needs legal review; the "Indian Case Law Toolkit" name has no unique source; no dataset or model was downloaded.
