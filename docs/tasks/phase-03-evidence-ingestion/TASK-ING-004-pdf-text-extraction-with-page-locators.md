# TASK-ING-004: PDF text extraction with page locators

Status: NOT_STARTED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Parser interface plus a first implementation (library per ADR-020 outcome).

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-003](../phase-03-evidence-ingestion/TASK-ING-003-ingestion-job-runner-and-status-machine.md)

## Implementation Steps
1. Define DocumentParser interface
2. Implement text-layer extraction with page numbers
3. Detect pages needing OCR

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/pdf.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Page numbers preserved
- [ ] Pages with empty text flagged

## Testing Requirements
Tests on text and scanned PDFs from fixtures. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
