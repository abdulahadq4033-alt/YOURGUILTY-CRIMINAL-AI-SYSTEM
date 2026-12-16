# TASK-RAG-001: Chunk, locator and citation schemas

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: SMALL

## Objective
Finalize ChunkMeta, Locator, Citation, RetrievedPassage models.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md), [TASK-ING-006](../phase-03-evidence-ingestion/TASK-ING-006-normalization-and-structure-aware-chunking.md)

## Implementation Steps
1. Implement per RAG docs
2. Add JSON schema export
3. Version the schema

## Expected Files / Modules
backend/yourguilty/case_intelligence/schemas.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Schemas match docs
- [x] Locator supports page, time range, frame

## Testing Requirements
Serialization tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented the versioned RAG schema contract in `backend/yourguilty/case_intelligence/schemas.py`. `ChunkMeta` carries the documented case/document/evidence/version/chunk identity, media and source type, exact locator, source kind, extractor identity/confidence, `TimeSet`, `AccessLabel` hint, extraction status, optional language, and unique advisory annotations. `Citation` enforces a non-blank quote of at most 200 characters, and `RetrievedPassage` carries the scored passage plus a citation that must reference the same `evidence_id`. All models are frozen and strict, and reuse the shared domain `Locator` (page/line, time range, frame timestamp, optional bbox) rather than introducing a second locator type.

Added `SCHEMA_VERSION = "1.0"` and `export_json_schemas()`, which returns a JSON-serializable bundle for `ChunkMeta`, `Locator`, `Citation`, and `RetrievedPassage`. Added eight contract/serialization tests covering JSON round-trips, page/time/frame locators, immutability, extra/missing fields, confidence and annotation bounds, quote limits, cross-evidence citation rejection, non-finite scores, and schema-export versioning.

Files changed: `backend/yourguilty/case_intelligence/schemas.py`, `backend/tests/test_rag_schemas.py`, `docs/rag/EVIDENCE_INGESTION.md`, `docs/rag/RAG_ARCHITECTURE.md`, task file, and tracker.

Tests run (from `backend`): `.\.venv\Scripts\python.exe -m pytest -q tests\test_rag_schemas.py` -> 8 passed; `.\.venv\Scripts\python.exe -m pytest -q` -> 328 passed, 4 skipped, 1 warning (live PostgreSQL privilege tests skipped without their dedicated environment); `.\.venv\Scripts\ruff.exe check .` -> clean; `.\.venv\Scripts\lint-imports.exe` -> 6 kept, 0 broken.

Deviations: none. The existing domain `Locator` was already sufficient; it is re-exported in the schema bundle instead of being duplicated.

Open issues: quote verification against source text, neighbor expansion, and permission re-checks belong to RAG-008/RAG-013 and are not claimed here. `ChunkMeta.label` remains a non-authoritative propagation hint; access is resolved by `PermissionService`.
