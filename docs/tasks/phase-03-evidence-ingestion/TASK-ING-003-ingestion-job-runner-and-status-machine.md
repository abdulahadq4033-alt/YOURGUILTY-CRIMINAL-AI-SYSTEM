# TASK-ING-003: Ingestion job runner and status machine

Status: COMPLETED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
In-process worker with idempotent jobs.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-001](../phase-03-evidence-ingestion/TASK-ING-001-original-file-store-hashing-and-evidence-versions.md)

## Implementation Steps
1. Define job model and states
2. Implement runner with retries and timeouts
3. Re-run creates new extractor version without duplicates

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/jobs.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Failed jobs record reason
- [x] Idempotent reprocessing

## Testing Requirements
Job state machine tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented in `backend/yourguilty/case_intelligence/ingest/jobs.py`, `backend/yourguilty/store/models/ingest.py`, migration `backend/alembic/versions/0008_ingestion_jobs.py`, domain enums/ids, and 16 tests in `backend/tests/test_ingest_jobs.py`.

What was implemented:
- **Durable jobs**: `ingestion_jobs` stores one row per stage (`extract`/`chunk`/`index`) and evidence version, with `queued → running → succeeded|failed` states, attempt counts, retry limits, timeout, timestamps, and a bounded error record. The migration was applied live and `alembic check` reports no drift.
- **Idempotent enqueue**: the default key is derived from stage + evidence version + handler name/version, so resubmitting the same work returns the same row. `rerun=True` creates a distinct execution (new extractor run), and an explicit `idempotency_key` is supported when the caller owns dedup identity.
- **Atomic claim**: only a queued row can transition to running; a second run raises `JobStateError` without invoking the handler.
- **Retries and failures**: `JobError(retryable=True)` returns the job to `queued` until `max_attempts`; `PermanentJobError` fails immediately. Unexpected exceptions are retried but persist only the exception class name, because exception text may contain private content. `result_summary` must be JSON-serializable.
- **No partial derived rows**: handlers run inside a SAVEPOINT, so a failing or timed-out stage leaves no documents/chunks behind. Handlers must not call `session.commit()`.
- **Timeout**: the runner checks elapsed wall-clock time when the handler returns and fails the job as `timeout`, rolling back its savepoint. A handler that can block must enforce `context.remaining_seconds` itself or use a subprocess.
- **Pipeline status**: `pipeline_status` derives `registered → extracted → chunked → indexed` from the latest job per stage and reports `failed` when the latest stage failed; a successful rerun clears an earlier failure.

Verification: 16 job tests cover idempotent enqueue, explicit reruns, handler-version changes, association/limit validation, duplicate-stage registration, success, permanent and retryable failures, retry exhaustion, unexpected-exception redaction, rollback on failure, savepoint persistence on success, timeout rollback, JSON-safe results, `run_pending` ordering/limits, pipeline status transitions, and model validation. Full backend suite at completion: 188 passed, 4 skipped; ruff clean; all 6 import-linter contracts kept.

Deviations: timeouts are enforced after the handler returns (an in-process thread cannot be safely killed), so blocking parsers must honor the deadline themselves; handlers own their transaction boundaries but must not commit; only the exception class name is stored for unexpected failures. Open issues: there is no scheduler/worker loop yet (`run_pending` is pull-based), and Redis/ARQ remains deferred per ADR-007 until long jobs justify it; ING-014 will expose job status over HTTP.
