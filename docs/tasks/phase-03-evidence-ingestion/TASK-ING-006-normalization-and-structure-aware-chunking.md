# TASK-ING-006: Normalization and structure-aware chunking

Status: NOT_STARTED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Chunk with locators and neighbor links.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-004](../phase-03-evidence-ingestion/TASK-ING-004-pdf-text-extraction-with-page-locators.md)

## Implementation Steps
1. Normalize text
2. Chunk by paragraphs/sections; statements by Q/A or speaker turn
3. Persist chunks with locator, neighbors, source_kind

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/chunk.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Every chunk has locator and evidence_version
- [ ] Chunk sizes within config

## Testing Requirements
Property tests: concatenation coverage, no empty chunks. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
