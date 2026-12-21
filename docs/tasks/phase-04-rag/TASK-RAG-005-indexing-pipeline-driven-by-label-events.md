# TASK-RAG-005: Indexing pipeline driven by label events

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Embed and index chunks into the right scope; move/copy on disclosure/admission.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-002](../phase-04-rag/TASK-RAG-002-embedding-service-interface-and-bge-m3-implementation.md), [TASK-RAG-003](../phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md), [TASK-RAG-004](../phase-04-rag/TASK-RAG-004-scoped-lexical-index-bm25-or-qdrant-sparse.md), [TASK-ING-009](../phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md)

## Implementation Steps
1. Index after label assignment only
2. Handle grant/disclosure/admission events
3. Reindex on extractor version change

## Expected Files / Modules
backend/yourguilty/case_intelligence/index/pipeline.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] A newly admitted item appears in record scope only after the event
- [x] Never indexed before label exists

## Testing Requirements
Workflow tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Label-driven chunk indexing, lifecycle event handlers, supersession cleanup, and `ING-015` annotation recomputation in `backend/yourguilty/case_intelligence/index/pipeline.py` backed by `backend/yourguilty/store/repositories/indexing.py`.

Modules added / changed:
- Added `backend/yourguilty/store/repositories/indexing.py` — `IndexableChunk` and `IndexingRepository` (`get_evidence_case_id`, `load_current_chunks_for_evidence` excluding superseded generations per `ING-006`, `list_superseded_chunk_ids_for_evidence`, `list_all_chunk_ids_for_evidence`, `set_chunk_embedding_ref`). Exported from `store/repositories/__init__.py`.
- Added `backend/yourguilty/case_intelligence/index/pipeline.py` — `IndexingError`, `IndexingLabelError`, `IndexBatchResult`, `ReindexResult`, `LoggingIndexAuditSink` (identifier-only structured log sink), `resolve_scopes_for_label()`, and `IndexingPipeline` (`index_evidence`, `handle_grant`, `handle_disclosure`, `handle_submission`, `handle_admission`, `handle_grant_revoked`, `reindex_evidence`). Validates every chunk's `AccessLabel` before embedding/writing, checks embedder-index compatibility, recomputes `detect_injection_annotations` (`ING-015`), writes provenance metadata, updates `embedding_ref`, and routes all visibility changes through `ScopeManager`.
- Updated `backend/yourguilty/case_intelligence/index/__init__.py` — exported pipeline public symbols (import-sorted).
- Added `backend/tests/test_rag_indexing_pipeline.py` — 9 tests covering fail-closed label gate, full private→grant/disclosure→submission→admission→revoke lifecycle across both dense and lexical search, `allowed_scopes` widening guard, `started` audit failure blocking admission, supersession + extractor-version re-index with `injection_suspect` annotation recomputation, and `LoggingIndexAuditSink` secret/canary omission.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 112 files, 448 dependencies. Contracts: 6 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `471 passed, 4 skipped, 1 warning in 27.14s` (including `test_repository_scoped.py` confinement check; 4 skips are opt-in live Postgres tests when `RUN_POSTGRES_PRIVILEGE_TESTS=1` is unset)
- Live Qdrant `v1.20.3` `IndexingPipeline` smoke test (`http://127.0.0.1:6333`, `create_payload_indexes=True`, label-gated private index → empty `record` → submission → admission → lexical `21:30` hit in `record` → cleanup) → `LIVE_PIPELINE_SMOKE=OK`, `LEFTOVERS= []` (exit 0)

Acceptance criteria:
- [x] A newly admitted item appears in `record` scope only after the event (verified in `test_private_to_grant_disclosure_submission_admission_and_revoke` and live Qdrant smoke test; `started` audit failure also blocks admission copy).
- [x] Never indexed before label exists (`index_evidence` validates every chunk label before embedding or Qdrant writes; empty, missing, invalid, and empty-`principals` labels raise `IndexingLabelError` with zero embedder calls and zero writes).

Deviations from spec:
- Scoped to extracted chunks (`chk_*`); derived observations (`obs_*`) defer to `TASK-RAG-015` (`POST_MVP`) and record-transcript points without `evidence_id` defer to `ORC-002`.
- Provides `LoggingIndexAuditSink` (identifier-only structured logs) alongside injected `IndexAuditSink`; durable DB audit table migration is deferred to Phase 07 (`GOV-*`).

Open issues / follow-ups:
- `TASK-RAG-005` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Once `COMPLETED`, `TASK-RAG-006` (*Hybrid retrieval with Reciprocal Rank Fusion*) is unblocked.
