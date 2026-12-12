# TASK-ING-010: Audio transcription (faster-whisper)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 3
Scope: POST_MVP
Estimated Complexity: MEDIUM

## Objective
Timestamped transcript segments as searchable chunks.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-003](../phase-03-evidence-ingestion/TASK-ING-003-ingestion-job-runner-and-status-machine.md), [TASK-ING-009](../phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md)

## Implementation Steps
1. Wrap faster-whisper behind AsrEngine
2. Segment to chunks with t_start/t_end and confidence
3. Handle model unload to save memory

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/audio.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Segments carry timestamps
- [ ] Transcripts marked derived

## Testing Requirements
Test on a short fixture clip. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
