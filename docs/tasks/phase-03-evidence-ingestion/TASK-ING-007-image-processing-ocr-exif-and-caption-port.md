# TASK-ING-007: Image processing: OCR, EXIF and caption port

Status: NOT_STARTED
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
- [ ] Original preserved; observation marked derived with confidence
- [ ] EXIF stored separately from event_time

## Testing Requirements
Tests with image fixtures. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
