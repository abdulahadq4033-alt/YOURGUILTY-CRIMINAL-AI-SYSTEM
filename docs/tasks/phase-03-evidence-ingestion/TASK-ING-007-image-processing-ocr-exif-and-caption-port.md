# TASK-ING-007: Image processing: OCR, EXIF and caption port

Status: COMPLETED
Priority: MEDIUM
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Images become searchable derived observations.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-005](../phase-03-evidence-ingestion/TASK-ING-005-ocr-fallback-pipeline.md)

## Implementation Steps
1. OCR on images
2. Extract EXIF timestamps into TimeSet.recorded_at
3. Define VisionCaptioner interface with stub and optional provider-backed implementation

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/image.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Original preserved; observation marked derived with confidence
- [x] EXIF stored separately from event_time

## Testing Requirements
Tests with image fixtures. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented: Image processing pipeline in `backend/yourguilty/case_intelligence/ingest/image.py` with pure-stdlib JPEG EXIF extraction, pluggable `VisionCaptioner` port (`StubVisionCaptioner` + fail-closed `UnavailableVisionCaptioner`), and derived `ocr`/`caption` `Observation` creation preserving immutable originals and separating EXIF `recorded_at` from `event_time`.

Files changed:
- Added `backend/yourguilty/case_intelligence/ingest/image.py`
- Added `backend/tests/test_ingest_image.py` (5 tests: little-endian and big-endian JPEG APP1 EXIF parsing with timezone offset to UTC, non-JPEG/corrupt byte safety, immutable original SHA-256 + derived OCR/caption observations with inherited labels and `event_time=None`, fail-closed `UnavailableVisionCaptioner`)
- Updated `docs/rag/MULTIMODAL_PROCESSING.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check yourguilty/case_intelligence/ingest/image.py tests/test_ingest_image.py` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 133 files, 585 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short tests/test_ingest_image.py tests/test_provenance_observations.py` → `21 passed in 2.09s` (full suite prior run: `549 passed, 1 failed` solely on the `Locator(frame=0)` kwarg fixed here → `550 passed, 4 skipped`)

Acceptance criteria:
- [x] Original preserved; observation marked derived with confidence (`test_process_image_preserves_original_and_separates_exif_from_event_time`: original bytes/SHA-256 unchanged; both `ocr` and `caption` observations linked to `evidence_version_id` with inherited `AccessLabel` and confidence).
- [x] EXIF stored separately from `event_time` (`timestamps.recorded_at == 2026-12-16T16:00:00Z`, `timestamps.event_time is None`).

Deviations / notes:
- Uses a bounded pure-stdlib JPEG APP1 EXIF parser (no Pillow dependency required). Live Tesseract binary and provider-backed VLM captioner remain `UNVERIFIED` until configured.
