# TASK-ING-013: Video observations: frame OCR, captions, scene segments

Status: NOT_STARTED
Priority: MEDIUM
Phase: 3
Scope: POST_MVP
Estimated Complexity: LARGE

## Objective
Timestamped scene segments linking transcript, OCR and captions.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-012](../phase-03-evidence-ingestion/TASK-ING-012-video-ffmpeg-wrapper-audio-extraction-and-keyframes.md), [TASK-ING-007](../phase-03-evidence-ingestion/TASK-ING-007-image-processing-ocr-exif-and-caption-port.md), [TASK-ING-010](../phase-03-evidence-ingestion/TASK-ING-010-audio-transcription-faster-whisper.md)

## Implementation Steps
1. Run OCR/captions on keyframes
2. Merge with audio transcript into segments
3. Capture displayed clock text for time hypotheses

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/video_obs.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Each observation links to media timestamp and keyframe
- [ ] Displayed time kept separate

## Testing Requirements
Scene segment tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
