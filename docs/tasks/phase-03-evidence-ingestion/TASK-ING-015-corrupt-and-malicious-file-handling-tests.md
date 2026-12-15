# TASK-ING-015: Corrupt and malicious file handling tests

Status: COMPLETED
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
- [x] No crash; status recorded
- [x] Injection text carries an `injection_suspect` annotation

## Testing Requirements
Tests themselves. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented hostile-input regression suite in `backend/tests/ingest/test_hostile_inputs.py` (plus package marker `backend/tests/ingest/__init__.py`) with minimal production annotation support in `backend/yourguilty/case_intelligence/ingest/chunk.py`; docs updated in `docs/rag/EVIDENCE_INGESTION.md`, `docs/rag/MULTIMODAL_PROCESSING.md`, and `docs/ARCHITECTURAL_DECISIONS.md` (open issues).

What was implemented:
- **Hostile fixtures/regressions**: truncated PDF fails `validate_upload` with `corrupt_file`, `parse_pdf` rejects it with `corrupt_pdf`, and `validate_and_store` writes a digest-addressed quarantine record plus JSON sidecar (`reason=corrupt_file`, hash, size, filename, detected magic) with no original-store writes and no evidence-version/document/chunk/observation rows.
- **Corrupt PDF past the upload gate**: a trailer-only PDF (`%PDF-1.7\n%%EOF\n`) passes the byte-level gate with `pdf_page_count == 0`; the EXTRACT job maps `PdfParseError` to `PermanentJobError`, records `failed` status with `last_error_code="corrupt_pdf"` and detail `No indirect objects found`, sets pipeline status `failed`, and leaves no partial document/chunk rows.
- **Oversized files**: rejected with `FILE_TOO_LARGE`, no quarantine retention, no evidence rows, and no indexing; an endless stream is read only to cap + 1 byte.
- **Injection PDF end-to-end**: a valid two-page PDF with prompt-injection and tool-lure text parses, chunks, and persists with verbatim text/locator/label; chunk(s) containing the lures carry `annotations == ("injection_suspect",)`, benign page-2 chunks stay unannotated, and no observation or job rows are fabricated from the instructions.
- **Annotation support**: `chunk.py` exposes `INJECTION_SUSPECT_ANNOTATION`, `detect_injection_annotations(text)` (five conservative regex families covering ignore-instructions, reveal hidden truth/credentials, `SYSTEM:`/`DEVELOPER:` directives, tool-call lures, and unrestricted-persona jailbreaks), and validated immutable `Chunk.annotations: tuple[str, ...]`. Detection runs on final assembled chunk text (including overlap) without modifying, stripping, or executing evidence text.

Verification: targeted `tests/ingest/test_hostile_inputs.py` passed (17 cases); full backend suite `294 passed, 4 skipped, 1 warning`; `ruff check .` clean; import-linter `6 kept, 0 broken`.

Deviations: minimal production annotation support was required because `Chunk` had no annotations field and no `injection_suspect` behavior existed; no schema migration was added. Annotations are metadata-only in memory and are not persisted because DB-003 `extracted_chunks` has no annotations column.

Open issues: annotation persistence remains pending for RAG indexing/retrieval and HAR-010/TST-006 (recompute from chunk text or add storage via a future migration); the regex detector is heuristic/advisory and not a security boundary, so INV-10 untrusted-text framing and permission checks remain mandatory. Logged in `docs/ARCHITECTURAL_DECISIONS.md` "Open issues".
