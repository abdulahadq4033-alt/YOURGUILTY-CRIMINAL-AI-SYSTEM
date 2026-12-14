# TASK-ING-002: Upload validation and file safety

Status: COMPLETED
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
- [x] Disallowed types rejected
- [x] Quarantined files never indexed

## Testing Requirements
Tests with crafted bad files. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented in `backend/yourguilty/case_intelligence/ingest/validate.py`, configuration in `backend/yourguilty/core/config.py`, `.env.example`, and 30 tests in `backend/tests/test_ingest_validate.py`.

What was implemented:
- **Allow-list**: extension + magic-number agreement for `.pdf`, `.txt`, `.md`, `.png`, `.jpg`/`.jpeg`, `.webp`, `.tif`/`.tiff`. Unsupported extensions, renamed binaries, hidden-file names, traversal/control characters, Windows reserved names, and overlong names are rejected with stable codes.
- **Limits**: `MAX_UPLOAD_BYTES` (default 25 MiB), `MAX_PDF_PAGES` (default 500), and `PARSER_TIMEOUT_SECONDS` (default 60) are server-side validated settings; `UploadLimits.from_settings` is the only client-independent source. Reads are chunked and bounded to cap + 1 byte, so a lying length or endless stream cannot exhaust memory.
- **File safety**: empty/whitespace-only files, NUL-containing or non-UTF-8 text, corrupt PDFs (missing `%%EOF`), encrypted PDFs (`/Encrypt`), active-content PDFs (`/JavaScript`, `/JS`, `/Launch`, `/EmbeddedFile`, `/OpenAction`), and page-cap violations are rejected before any parser runs.
- **Quarantine**: `QuarantineStore` writes rejected bytes to `<QUARANTINE_STORAGE_DIR>/<case>/<sha256>.quarantine` (owner-only, read-only content) with a JSON sidecar recording the reason, digest, size, original filename, detected magic, and timestamp. Entries are digest-addressed and idempotent; the untrusted filename is never used as a path.
- **No-index guarantee**: `validate_and_store` resolves the evidence row, validates, quarantines rejections, and only then calls ING-001's `create_evidence_version`. Rejected uploads create no `evidence_versions`, `documents`, or `extracted_chunks` rows and never touch the original store; accepted uploads still deduplicate normally.
- Documented the extraction-time page re-check in `docs/rag/MULTIMODAL_PROCESSING.md`.

Verification: 30 tests passed (valid types, disallowed extensions, magic mismatch, empty/binary/bad-encoding text, bounded oversize reads, corrupt/encrypted/JS PDFs, page cap, unsafe filenames, quarantine content/sidecar/idempotency, zero indexed rows for rejected uploads, no retention for oversize uploads, accepted-file dedup, settings defaults/validation). Full backend suite 172 passed, 4 skipped; ruff clean; all 6 import-linter contracts kept.

Deviations: PDF page counting is a conservative `/Type /Page` byte scan, not a parser; pages hidden in compressed object streams can under-count, so ING-004 must re-check the cap (marked `UNVERIFIED` for that case). Text support is UTF-8 (with BOM) only. Oversized uploads are rejected without quarantine retention to honor the memory cap. `PARSER_TIMEOUT_SECONDS` is configured here but enforced by the job runner and extraction tasks (ING-003/ING-004). Open issues: optional virus-scan hook and real PDF parsing remain for their dedicated tasks.
