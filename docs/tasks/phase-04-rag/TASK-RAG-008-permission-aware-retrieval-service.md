# TASK-RAG-008: Permission-aware retrieval service

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: LARGE

## Objective
Scope → search → post-check pipeline; the only retrieval entry point.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-006](../phase-04-rag/TASK-RAG-006-hybrid-retrieval-with-reciprocal-rank-fusion.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md), [TASK-DB-010](../phase-02-database/TASK-DB-010-canary-leak-test-harness.md)

## Implementation Steps
1. Resolve allowed ids; empty scope returns empty
2. Inject filters server-side; re-authorize returned rows
3. Never expose exclusion counts or reasons

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/service.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] INV-01/02/11 tests pass
- [x] No direct index access from agents (import rule)

## Testing Requirements
Canary leak tests across dense/sparse/rerank outputs. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: `PermissionAwareRetrievalService` — the sole retrieval entry point enforcing `scope → hybrid search → can_read_chunk → optional rerank → can_read_chunk` — plus the `agents-no-direct-index` `import-linter` contract.

Modules added / changed:
- Updated `backend/yourguilty/permissions/service.py` — added `resolve_principal_context(principal, trial_id)` reusing `_resolve_for_trial`.
- Updated `backend/.importlinter` — added `agents-no-direct-index` contract forbidding `yourguilty.agents` from importing `yourguilty.case_intelligence.index` or `qdrant_client`.
- Added `backend/yourguilty/case_intelligence/retrieval/service.py` — `RetrievalRequest`, `RetrievalHit`, `RetrievalResponse` (no exclusion counts or denial reasons), `resolve_scopes_for_principal()`, and `PermissionAwareRetrievalService` (fails closed for unknown/spectator/cross-case/empty-allowed before embedding or querying, re-authorizes every candidate via `can_read_chunk` both before and after reranking).
- Updated `backend/yourguilty/case_intelligence/retrieval/__init__.py` — exported service symbols.
- Added `backend/tests/test_rag_retrieval_service.py` — 4 tests covering canary leak isolation across dense/lexical/rerank (reranker spy confirms unauthorized canaries never enter reranker), identical empty response shape (`INV-11`) for spectator/unknown/missing-trial/cross-case callers, mid-flight grant revocation dropped by final post-check, and `agents-no-direct-index` contract presence.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 115 files, 481 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `502 passed, 4 skipped, 1 warning in 22.62s` (4 skips = opt-in live Postgres tests)
- Live Qdrant `v1.20.3` `PermissionAwareRetrievalService` smoke test (`juror` sees only `chk_rec`, `spectator` sees empty, `CANARY-PRIV` isolated, cleanup) → `LIVE_RETRIEVAL_SVC_SMOKE=OK`, `LEFTOVERS= []` (exit 0)

Acceptance criteria:
- [x] INV-01/02/11 tests pass (`test_canary_isolation_across_dense_lexical_and_rerank`, `test_unauthorized_callers_receive_identical_empty_response`, `test_mid_flight_revocation_dropped_by_final_post_check`).
- [x] No direct index access from agents (import rule) (`agents-no-direct-index` added to `backend/.importlinter` and verified `KEPT`).

Deviations from spec:
- Implemented in `backend/yourguilty/case_intelligence/retrieval/service.py` (matching existing `retrieval/` package layout).

Open issues / follow-ups:
- `TASK-RAG-008` is a security-boundary task marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Once `COMPLETED`, `TASK-RAG-010` (*Temporal retrieval*), `TASK-RAG-012` (*Claim-oriented retrieval*, also needs `RAG-011`), and `TASK-RAG-013` (*Context assembly, citations and quote verification*) are unblocked.
