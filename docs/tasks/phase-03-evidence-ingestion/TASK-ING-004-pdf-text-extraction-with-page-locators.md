# TASK-ING-004: PDF text extraction with page locators

Status: COMPLETED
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
- [x] Page numbers preserved
- [x] Pages with empty text flagged

## Testing Requirements
Tests on text and scanned PDFs from fixtures. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented in `backend/yourguilty/case_intelligence/ingest/pdf.py`, with `OCR_MIN_TEXT_CHARS` added to `backend/yourguilty/core/config.py` and `UploadLimits` in `backend/yourguilty/case_intelligence/ingest/validate.py`, plus 14 tests in `backend/tests/test_ingest_pdf.py`.

What was implemented:
- **Parser interface**: `DocumentParser` protocol (`name`, `version`, `supported_media_types`, `parse(data, limits, deadline)`), immutable `ParsedDocument`/`ParsedPage` value objects, `parse_pdf`, and `parse_evidence_version` (reads the immutable original and verifies its SHA-256 before parsing). This matches the `DocumentParser.parse(file) -> ParsedDocument` contract in `RAG_COMPONENT_MIGRATION.md`.
- **Text-layer extraction**: follows the catalog page tree so page numbers are document order, not object order; falls back to object order only when no tree exists. Decodes uncompressed, FlateDecode, ASCIIHexDecode, and ASCII85Decode streams, including PNG predictors and page objects stored in compressed `/ObjStm` object streams. Interprets `Tj`, `TJ`, `'`, `"`, `Td`/`TD`, `Tm`, and `T*`, decodes literal-string escapes, hex strings, Latin-1, and UTF-16BE/UTF-8-BOM strings, and normalizes readable lines.
- **Page locators**: every page carries its 1-based `page_number` and a domain `Locator(page=n)`; `ParsedDocument.text` joins pages with blank lines.
- **OCR detection**: a page is flagged `needs_ocr=True` when its non-whitespace character count is below `OCR_MIN_TEXT_CHARS` (default 20). Empty and image-only pages are flagged; ING-004 does not run OCR.
- **Limits and safety**: re-checks the real page count against `MAX_PDF_PAGES` after object-stream expansion (ING-002's byte scan can under-count), rejects encrypted/corrupt/headerless/no-page PDFs, caps per-stream and per-document decompression, caps object count, and enforces a cooperative deadline that reports a retryable `timeout`.

Verification: 14 tests cover the parser contract, multi-page locators, page-tree order, Flate and PNG-predictor streams, text operators/escapes/encodings, quote operators, empty/image-only/short-page OCR flags, object-stream expansion and page-cap re-check, predictor object streams, encrypted/corrupt/page-less rejection, unsupported filters, cooperative timeout, settings validation, and digest verification of stored originals. Full backend suite: 202 passed, 4 skipped; ruff clean; all 6 import-linter contracts kept.

Deviations: ADR-020 is still `UNDER EVALUATION`, so no third-party PDF engine was added. The shipped `PdfTextParser` is a real but deliberately conservative baseline: Type0/CID fonts and `/ToUnicode` CMaps are not decoded, text inside Form XObjects is not traversed, and the timeout is cooperative (zlib cannot be interrupted, though output is hard-capped). It is `UNVERIFIED` how well the baseline handles arbitrary real-world PDFs; a full engine must be selected by ADR-020 and swapped behind the same interface. Open issues are logged in `docs/ARCHITECTURAL_DECISIONS.md`: ING-005 may flag CID-encoded text as OCR-needed, and table extraction remains `UNDER EVALUATION`.
