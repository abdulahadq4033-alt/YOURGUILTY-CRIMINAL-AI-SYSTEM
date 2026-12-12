# TASK-ING-012: Video: FFmpeg wrapper, audio extraction and keyframes

Status: NOT_STARTED
Priority: MEDIUM
Phase: 3
Scope: POST_MVP
Estimated Complexity: LARGE

## Objective
Safe FFmpeg usage and keyframe selection.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-003](../phase-03-evidence-ingestion/TASK-ING-003-ingestion-job-runner-and-status-machine.md)

## Implementation Steps
1. Wrapper with allow-listed arguments and timeouts
2. Extract audio track
3. Scene-change keyframes with interval fallback; store frames with timestamps

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/video.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No shell string interpolation
- [ ] Keyframes mapped to timestamps

## Testing Requirements
Tests on short fixture video; corrupt video handled. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
