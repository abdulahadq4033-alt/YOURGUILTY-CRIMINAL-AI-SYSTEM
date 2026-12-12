# TASK-ING-002: Upload validation and file safety

Status: NOT_STARTED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Allow-list types, size/page caps, quarantine, parser limits.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-001](../phase-03-evidence-ingestion/TASK-ING-001-original-file-store-hashing-and-evidence-versions.md)

## Implementation Steps
1. Magic-number and extension checks
2. Size/page limits from config
3. Quarantine path and status for failures

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/validate.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Disallowed types rejected
- [ ] Quarantined files never indexed

## Testing Requirements
Tests with crafted bad files. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
