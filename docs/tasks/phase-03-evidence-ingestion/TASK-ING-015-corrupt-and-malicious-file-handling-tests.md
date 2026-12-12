# TASK-ING-015: Corrupt and malicious file handling tests

Status: NOT_STARTED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Regression tests for hostile inputs.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-002](../phase-03-evidence-ingestion/TASK-ING-002-upload-validation-and-file-safety.md), [TASK-ING-006](../phase-03-evidence-ingestion/TASK-ING-006-normalization-and-structure-aware-chunking.md)

## Implementation Steps
1. Create fixtures: truncated PDF, PDF with injection text, oversized file
2. Assert quarantine/flags
3. Assert injected text is treated as data downstream

## Expected Files / Modules
backend/tests/ingest/test_hostile_inputs.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No crash; status recorded
- [ ] Injection text carries an `injection_suspect` annotation

## Testing Requirements
Tests themselves. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
