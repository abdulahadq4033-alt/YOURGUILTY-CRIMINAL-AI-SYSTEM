# TASK-ING-011: Speaker diarization evaluation

Status: NOT_STARTED
Priority: LOW
Phase: 3
Scope: RESEARCH
Estimated Complexity: MEDIUM

## Objective
Evaluate whether diarization is worth adding.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-010](../phase-03-evidence-ingestion/TASK-ING-010-audio-transcription-faster-whisper.md)

## Implementation Steps
1. Pick candidate libraries (UNVERIFIED) and check licenses/gated models
2. Run on fixtures; measure error
3. Recommend adopt/skip

## Expected Files / Modules
docs/audit/DIARIZATION.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Report with measurements
- [ ] Decision recorded

## Testing Requirements
Evaluation scripts committed. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
