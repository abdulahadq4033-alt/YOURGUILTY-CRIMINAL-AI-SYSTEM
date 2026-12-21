# TASK-ING-005: OCR fallback pipeline

Status: COMPLETED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
OCR scanned pages with confidence capture (Tesseract first; PaddleOCR pluggable).

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-004](../phase-03-evidence-ingestion/TASK-ING-004-pdf-text-extraction-with-page-locators.md)

## Implementation Steps
1. Define OcrEngine interface
2. Implement Tesseract engine
3. Store confidence and flag low-confidence pages

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/ocr.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Scanned fixture yields text with confidence
- [x] Low-confidence flagged

## Testing Requirements
OCR accuracy smoke test on fixtures. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented: Pluggable OCR fallback pipeline in `backend/yourguilty/case_intelligence/ingest/ocr.py` with `OcrEngine`, subprocess-bounded `TesseractOcrEngine` (TSV per-word confidence), lazy `PaddleOcrEngine` placeholder, and `run_ocr_fallback()`.

Files changed:
- Added `backend/yourguilty/case_intelligence/ingest/ocr.py`
- Added `backend/tests/test_ingest_ocr.py` (10 tests: TSV high/low confidence parsing, fallback selectively OCRing scanned pages, native passthrough, missing page image marked `FAILED`, safe subprocess args/no shell, missing binary & timeout retryable errors, language flag-injection guard, PaddleOCR unavailable error)
- Updated `docs/rag/MULTIMODAL_PROCESSING.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check yourguilty/case_intelligence/ingest/ocr.py tests/test_ingest_ocr.py` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 131 files, 572 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q tests/test_ingest_ocr.py tests/test_ingest_pdf.py` → `24 passed in 3.82s`

Acceptance criteria:
- [x] Scanned fixture yields text with confidence (`test_parse_tesseract_tsv_high_and_low_confidence`, `test_run_ocr_fallback_processes_scanned_and_flags_low_confidence`, `test_tesseract_engine_invokes_subprocess_safely`).
- [x] Low-confidence flagged (`low_confidence=True`, `status=ExtractionStatus.LOW_CONFIDENCE`, `low_confidence_pages` includes both blurry and failed pages).

Deviations / notes:
- `tesseract` CLI binary is not installed on this machine (`ENVIRONMENT.md`), so live end-to-end binary execution remains `UNVERIFIED` until installed; TSV parsing and subprocess wiring are unit-tested.
- `PaddleOcrEngine` stays a lazy unavailable adapter until model-weight licenses are verified (`OPEN_SOURCE_REPOSITORIES.md`).
