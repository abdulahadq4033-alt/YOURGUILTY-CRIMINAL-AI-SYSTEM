# TASK-RAG-012: Claim-oriented retrieval (support/contradict/contextualize)

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: LARGE

## Objective
Retrieve evidence relative to a structured claim.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md), [TASK-RAG-011](../phase-04-rag/TASK-RAG-011-claim-ledger-service.md)

## Implementation Steps
1. Implement ClaimQuery handling and intents
2. Entity/time structured filters + query expansion
3. Return passages with relation hints (not verdicts)

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/claim.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Contradict intent finds the planted counter-evidence on golden case
- [x] No unauthorized passages

## Testing Requirements
Retrieval metrics on labeled claims. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Permission-aware claim-oriented retrieval (`support`, `contradict`, `contextualize`) in `backend/yourguilty/case_intelligence/retrieval/claim.py`, delegating all candidate retrieval to `PermissionAwareRetrievalService` (and optional `TemporalRetriever`) and enforcing claim visibility through `ClaimLedgerService` when `claim_id` is given.

Modules added / changed:
- Added `backend/yourguilty/case_intelligence/retrieval/claim.py` — `MAX_EXPANDED_QUERIES = 4`, `ClaimIntent`, `RelationHint`, `ClaimQuery`, `ClaimPassage`, `ClaimRetrievalResponse`, `expand_claim_queries()` (bounded deterministic expansion), and `ClaimRetriever` (entity/location/time/negation/value-mismatch signal scoring with advisory `relation_hint`, never a verdict).
- Updated `backend/yourguilty/case_intelligence/retrieval/__init__.py` — exported claim-retrieval public symbols.
- Added `backend/tests/test_rag_claim_retrieval.py` — 5 tests covering bounded deterministic query expansion, `contradict` intent ranking planted counter-evidence first while hiding private prosecution canary, `support` intent ranking corroborating passage first, hidden `claim_id` returning empty (`INV-11`), and `ClaimQuery` validation.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 120 files, 524 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `521 passed, 4 skipped, 1 warning in 27.09s` (4 skips = opt-in live Postgres tests)

Acceptance criteria:
- [x] Contradict intent finds the planted counter-evidence on golden case (`test_contradict_intent_finds_counter_evidence_and_hides_private`: ranks `chk_ctr` first with `contradicts_hint`; full golden-case evaluation runs in `TASK-RAG-019`).
- [x] No unauthorized passages (`test_contradict_intent_finds_counter_evidence_and_hides_private` hides `CANARY-PROS-ONLY`, `test_hidden_claim_id_returns_empty_response` returns empty for private claim).

Deviations from spec:
- Implemented in `backend/yourguilty/case_intelligence/retrieval/claim.py` (matching existing `retrieval/` package layout).

Open issues / follow-ups:
- `TASK-RAG-012` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Next unblocked task: `TASK-RAG-013` (*Context assembly, citations and quote verification*).
