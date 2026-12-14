# TASK-ING-001: Original file store, hashing and evidence versions

Status: COMPLETED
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
- [x] Same bytes stored once
- [x] Originals read-only on disk

## Testing Requirements
Tests for dedup and immutability. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented `FileStore` and `create_evidence_version` in `backend/yourguilty/case_intelligence/ingest/filestore.py`, with `ORIGINAL_STORAGE_DIR` in `backend/yourguilty/core/config.py` and 16 tests in `backend/tests/test_ingest_filestore.py`.

Behavior:
- Content-addressed paths: `<root>/<case_id>/<sha256>`; the root and case directories are created owner-only (`0700` on POSIX). Case ids and SHA-256 keys are validated against traversal and malformed input.
- Streaming SHA-256 while writing to a temp file with `fsync`; publication is atomic (hard link, with an exclusive-create/copy fallback) and never overwrites an existing original. A size mismatch at an existing content-addressed path raises `OriginalStoreCorruption` and leaves the bytes untouched.
- Originals are marked `0444` after publication; tests assert no write bits, `os.access(W_OK) is False`, and a normal `open("wb")` raises `PermissionError`. Temporary files are removed before the inode is made read-only so Windows cleanup works.
- Identical bytes deduplicate to the same path/inode (`deduplicated=True`) with no extra files or temp leftovers; byte and stream inputs hash identically.
- `create_evidence_version` verifies the evidence exists, stores the original, and inserts one immutable `evidence_versions` row with `sha256`, `file_uri`, `size_bytes`, provenance timestamps, and `clock_offset_note`, then points `evidence.current_version_id` at it. Re-storing the same bytes for the same evidence reuses the row (`created=False`); the same bytes already attached to a different evidence item raise `DuplicateOriginalError` rather than reattributing provenance.

Verification: 16 passed (root permissions, dedup, stream/bytes parity, read-only originals, corruption non-overwrite, traversal rejection, digest validation, version persistence, dedup reuse, duplicate-attribution rejection, missing-evidence failure, settings validation). Full backend suite 142 passed, 4 skipped; ruff clean.

Deviations: dedup is per case, matching the `evidence_versions(case_id, sha256)` unique constraint; the `FileStore` uses hard links when available and an exclusive-create copy fallback otherwise. Open issues: ING-002 must add type/size/magic-number validation before this store is exposed to uploads.
