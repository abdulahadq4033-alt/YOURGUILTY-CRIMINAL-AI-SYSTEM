# TASK-ING-008: Time model implementation

Status: NOT_STARTED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
TimeSet, TimeValue, ClockOffsetHypothesis storage and helpers.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md)

## Implementation Steps
1. Implement helpers to parse and store times with confidence
2. Offset hypotheses with provenance
3. Corrected-time computation that never overwrites displayed time

## Expected Files / Modules
backend/yourguilty/case_intelligence/provenance/time.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Original and corrected times coexist
- [ ] Hypotheses carry support references

## Testing Requirements
Tests incl. 15-minute-ahead CCTV clock scenario. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
