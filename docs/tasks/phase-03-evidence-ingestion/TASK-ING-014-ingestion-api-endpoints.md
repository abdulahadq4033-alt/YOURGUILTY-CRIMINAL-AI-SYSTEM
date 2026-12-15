# TASK-ING-014: Ingestion API endpoints

Status: COMPLETED
Priority: MEDIUM
Phase: 3
Scope: MVP
Estimated Complexity: SMALL

## Objective
Upload and job-status endpoints.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-003](../phase-03-evidence-ingestion/TASK-ING-003-ingestion-job-runner-and-status-machine.md), [TASK-FND-003](../phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md)

## Implementation Steps
1. Implement endpoints per api/API_CONTRACTS.md
2. Authorize by case owner
3. Return job ids

## Expected Files / Modules
backend/yourguilty/api/routes/evidence.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Upload creates a job
- [x] Unauthorized access gets the uniform response

## Testing Requirements
API tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented `POST /api/v1/cases/{case_id}/evidence` (multipart `file` + optional `title`, case-owner authorization) and `GET /api/v1/jobs/{job_id}` (owner-scoped safe job status) per `docs/api/API_CONTRACTS.md`, returning the queued job id from accepted uploads. Authorization uses a fail-closed MVP bearer-token map from `API_AUTH_TOKENS` with constant-time comparison and log/config redaction; missing, malformed, unknown, foreign-owner, and unconfigured credentials all produce the uniform RFC 7807 404, and missing jobs/cases are indistinguishable. Uploads provision evidence inside a SAVEPOINT, run ING-002 `validate_and_store`, update metadata from validated values, and enqueue an EXTRACT job; rejections/duplicates roll back all DB rows while retaining quarantined rejected bytes (unsupported 415, oversized 413, corrupt/etc. 422, duplicates 409, bad filename/empty 400). Added a lazy `IngestionRuntime` so health checks create no DB connections or storage directories, plus a baseline `DefaultExtractHandler` that extracts PDF text layers and UTF-8 text/markdown into `documents` without committing, maps parser/store failures to stable job error codes, and fails image jobs permanently with `ocr_not_implemented` pending ING-005/ING-007.

Files changed: `backend/yourguilty/api/{auth.py,dependencies.py,app.py}`, `backend/yourguilty/api/routes/{__init__.py,evidence.py}`, `backend/yourguilty/case_intelligence/ingest/{service.py,handlers.py}`, `backend/yourguilty/core/{config.py,logging.py}`, `.env.example`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/tests/{test_ingestion_api.py,test_config.py}`, `docs/api/API_CONTRACTS.md`, `docs/rag/{EVIDENCE_INGESTION.md,MULTIMODAL_PROCESSING.md}`, task file, and tracker.

Tests run (from `backend`): `.\.venv\Scripts\python.exe -m pytest -q` — 320 passed, 4 skipped, 1 warning (live Postgres privilege tests skipped without `RUN_POSTGRES_PRIVILEGE_TESTS=1`); `.\.venv\Scripts\ruff.exe check .` — clean; `.\.venv\Scripts\lint-imports.exe` — 6 kept, 0 broken. Targeted ING-014/config run: 36 passed.

Deviations: added `python-multipart>=0.0.34` for FastAPI form uploads; added the baseline EXTRACT handler in `ingest/handlers.py` beyond the suggested `api/routes/evidence.py` so accepted uploads create a real runnable job; bearer-token auth is a static environment map for MVP while the broader auth mechanism remains `UNDER EVALUATION`.

Open issues: OCR/image extraction remains blocked on ING-005/ING-007; chunk/index handlers are not registered yet; auth token rotation/revocation is configuration-only (restart/reload) at this stage; ADR-020 parser selection remains `UNDER EVALUATION`.
