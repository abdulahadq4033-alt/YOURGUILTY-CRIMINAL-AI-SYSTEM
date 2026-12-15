# TASK-ING-006: Normalization and structure-aware chunking

Status: COMPLETED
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
- [x] Every chunk has locator and evidence_version
- [x] Chunk sizes within config

## Testing Requirements
Property tests: concatenation coverage, no empty chunks. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented in `backend/yourguilty/case_intelligence/ingest/chunk.py`, with chunk settings added to `backend/yourguilty/core/config.py` and `.env.example`, plus 40 tests in `backend/tests/test_ingest_chunk.py` (including 25 generated-document property cases).

What was implemented:
- **Normalization**: `normalize_text` applies Unicode NFKC, line-ending cleanup, control and soft-hyphen removal, whitespace collapsing, and de-hyphenation across line breaks. `normalize_document` preserves page numbers and OCR flags and removes conservative repeated headers/footers (only the first or last non-empty line, at most 120 characters, repeated on at least 3 pages and 60% of a document; documents shorter than 3 pages are never stripped).
- **Structure-aware, page-local chunks**: `chunk_document`/`chunk_normalized_document` build blocks for headings, speaker/Q&A turns, bullets, and paragraphs. Headings and turns force boundaries; a heading stays with its following text when it fits. Oversized blocks split on sentence boundaries, then word boundaries, then characters. Chunks never cross a page, so every `Locator(page, line)` is exact.
- **Config and size invariants**: `CHUNK_TARGET_CHARS` (default 1200), `CHUNK_MAX_CHARS` (default 1800), and `CHUNK_OVERLAP_CHARS` (default 150) are validated in `AppSettings` and mapped by `ChunkingConfig.from_settings`. Overlap is word-aligned and truncated so no chunk exceeds `max_chars`; whitespace-only pages produce no empty chunks.
- **Evidence version, locator, and provenance**: every `Chunk` carries `evidence_version_id`, a domain `Locator(page, line)`, source page/line/offset bounds, `source_kind` (default `SourceKind.ORIGINAL`), and extractor identity. Persistence validates the chunk set's evidence version against `DocumentRow.evidence_version_id`; the database inherits the version through `extracted_chunks.document_id -> documents.evidence_version_id` as defined in `DATA_MODEL.md` (no denormalized evidence-version column was added). `persist_document` reuses an existing document for the same parser identity; `persist_chunks` writes rows and sets `document.parse_status = "chunked"`; `chunk_and_persist` combines both without committing, so it is safe inside a job handler savepoint.
- **Neighbors**: `ChunkSet.previous`, `next`, and `window` navigate in-memory chunks; `load_chunk_neighbors` reconstructs previous/current/next from persisted rows using `(document_id, chunk_index)`. Optional `supersede_existing=True` links re-chunked rows through `supersedes_id`, and neighbor lookup excludes superseded rows (no schema change beyond the existing `DATA_MODEL.md` columns).
- **Tests**: normalization rules; repeated margin stripping; heading/turn boundaries; page/line locators and evidence version; size bounds and non-empty chunks; generated-document coverage property over 25 seeds; oversized paragraph splitting; overlap bounds; whitespace-page skipping; heading chunking; ChunkSet navigation; persistence with label/locator/neighbors; mismatched-version rejection; re-chunk supersession and current-generation neighbors; settings validation.

Verification: new tests `40 passed`; full backend suite `242 passed, 4 skipped`; `ruff check .` clean; import-linter `6 kept, 0 broken`.

Deviations / scope notes: chunk sizing is character-based because embedding tokenizers are not part of this task; token-aware limits belong with the embedding/indexing stage. ING-006 ships the chunk library and persistence API; wiring a durable CHUNK stage handler and API belongs to the ingestion API/indexing tasks. The existing DB-008/DB-009 chunk readers still return superseded rows if re-chunking is used; this is logged in `docs/ARCHITECTURAL_DECISIONS.md` "Open issues log" for the indexing/retrieval work.

Commit: `4919bbc` (pushed to `origin main`).
