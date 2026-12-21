# TASK-RAG-003: Qdrant setup and scoped collection manager

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: LARGE

## Objective
Implement the scoping strategy (per-scope collections vs mandatory scope_key filter) after a leak test.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-FND-006](../phase-01-foundation/TASK-FND-006-docker-compose-for-postgres-and-qdrant.md), [TASK-RAG-001](../phase-04-rag/TASK-RAG-001-chunk-locator-and-citation-schemas.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Prototype both strategies
2. Leak-test with canaries and decide; record ADR
3. Implement ScopeManager (create, copy-on-disclosure, delete)

## Expected Files / Modules
backend/yourguilty/case_intelligence/index/qdrant_index.py, scope.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] No query path exists without server-injected scope
- [x] Copy-on-disclosure is an audited operation
- [x] Decision documented

## Testing Requirements
Leak tests with two principals. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Per-scope Qdrant indexing and audited scope lifecycle management in `backend/yourguilty/case_intelligence/index/` per `ADR-021`, with `qdrant-client>=1.20.1,<1.21` pinned in `backend/pyproject.toml` and `backend/uv.lock`.

Modules added:
- `errors.py` — typed exceptions (`CaseIndexError`, `ScopeError`, `IndexPointError`, `IndexQueryError`, `CollectionMetadataError`, `IndexAuditError`).
- `scope.py` — `ScopeKind` and `ScopeKey` (`record`, `judge_review`, `private:<principal>`) with validated `CaseId`/`PrincipalId`, safe collection-prefix validation, and deterministic SHA-256 compaction within Qdrant's 255-character limit.
- `metadata.py` — `build_collection_metadata()` / `read_collection_embedding_metadata()` storing `yourguilty` schema `1.0`, kind `evidence_chunks`, scope, and RAG-002 `EmbeddingIndexMetadata` inside Qdrant `config.metadata`.
- `audit.py` — `IndexOperation`, `AuditPhase`, identifier-only `IndexAuditEvent` (no text/queries/locators), and `IndexAuditSink` protocol.
- `qdrant_index.py` — `QdrantIndex` with deterministic UUIDv5 chunk point IDs, reserved payload key protection, mandatory server-built `case_id` + `scope_key` + `evidence_id IN allowed` filter, empty-allowed short-circuit, metadata/dimension/distance checks, and row-level post-checks (scope, allowed IDs, point ID, finite score).
- `manager.py` — `ScopeManager` implementing audited, idempotent `copy_on_disclosure()` (preserving source scope), `delete_scope()`, and `remove_points()`.
- `__init__.py` — public package exports.

Files changed:
- Added `backend/yourguilty/case_intelligence/index/{__init__,audit,errors,manager,metadata,qdrant_index,scope}.py`
- Added `backend/tests/test_rag_qdrant_index.py`, `backend/tests/test_rag_scope.py`, `backend/tests/test_rag_scope_strategies.py`
- Updated `backend/pyproject.toml`, `backend/uv.lock`
- Updated `docs/ARCHITECTURAL_DECISIONS.md` (`ADR-021` + `RAG-003` open issues entry), `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`
- Updated `docs/tasks/phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md` (`Status: COMPLETED`) and `docs/tasks/MASTER_TASK_TRACKER.md`

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 109 files, 412 dependencies. Contracts: 6 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `437 passed, 4 skipped, 1 warning in 25.25s` (4 skips are opt-in live Postgres role tests in `test_db_truth_isolation.py` when `RUN_POSTGRES_PRIVILEGE_TESTS=1` is unset)
- `uv --directory backend run --no-sync pytest -rs -q tests/test_db_truth_isolation.py tests/test_rag_qdrant_index.py tests/test_rag_scope.py tests/test_rag_scope_strategies.py` → `93 passed, 4 skipped in 3.26s`
- Live Qdrant `v1.20.3` smoke/leak script against `http://127.0.0.1:6333` with temporary prefix, `create_payload_indexes=True`, `config.metadata` round-trip, two-principal canary isolation, empty-allowed short-circuit, audited `copy_on_disclosure`, `remove_points`, and `delete_scope` cleanup → `LIVE_QDRANT_SMOKE=OK`, `LEFTOVERS= []` (exit 0)

Acceptance criteria:
- [x] No query path exists without server-injected scope (`QdrantIndex.search`/`scroll` require `ScopeKey` + `allowed_evidence_ids`; no raw collection-name or raw-filter method exists; verified by `test_rag_scope_strategies.py` and `test_rag_qdrant_index.py`).
- [x] Copy-on-disclosure is an audited operation (`ScopeManager` requires `IndexAuditSink`, emits identifier-only `started`/`completed`/`failed` events, blocks mutation when `started` fails; verified by `test_rag_scope.py` and live smoke test).
- [x] Decision documented (`ADR-021` recorded as `APPROVED` in `docs/ARCHITECTURAL_DECISIONS.md` and reflected in `docs/rag/RAG_ARCHITECTURE.md` and `docs/rag/RETRIEVAL_PIPELINE.md`).

Deviations from spec:
- Scoped index currently enforces `evidence_id` on evidence chunks only; record-transcript points without `evidence_id` are deferred to `TASK-RAG-005`.
- No durable production `IndexAuditSink` exists yet; callers inject a sink in tests until `TASK-RAG-005`/Phase 07 persists the events.

Open issues / follow-ups:
- Logged in `docs/ARCHITECTURAL_DECISIONS.md`: record-transcript points (`RAG-005`), durable `IndexAuditSink` (`RAG-005`/Phase 07), disclosure vector-duplication cost measurement (`RAG-019`), and Qdrant `config.metadata` fallback on server downgrade.
- Marked `COMPLETED` after owner sign-off on 2026-12-21 (reviewed commit `d1a687a` and live Qdrant `v1.20.3` smoke/isolation verification).
