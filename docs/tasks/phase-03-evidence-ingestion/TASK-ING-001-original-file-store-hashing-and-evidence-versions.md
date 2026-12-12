# TASK-ING-001: Original file store, hashing and evidence versions

Status: NOT_STARTED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Immutable storage of originals with dedup.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md)

## Implementation Steps
1. Implement FileStore (local FS) with content-addressed paths
2. Create evidence_version rows with sha256
3. Reject overwrites

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/filestore.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Same bytes stored once
- [ ] Originals read-only on disk

## Testing Requirements
Tests for dedup and immutability. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
