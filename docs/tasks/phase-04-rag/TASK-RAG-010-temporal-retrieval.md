# TASK-RAG-010: Temporal retrieval

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Filter/boost by event time with offset hypotheses.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md), [TASK-ING-008](../phase-03-evidence-ingestion/TASK-ING-008-time-model-implementation.md)

## Implementation Steps
1. Parse time constraints from request
2. Use separate time fields and confidence
3. Return corrected vs displayed time explicitly

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/temporal.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Retrieves passages around 21:30 including offset-corrected CCTV

## Testing Requirements
Golden-case temporal queries. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Permission-aware temporal retrieval with clock-offset hypothesis resolution in `backend/yourguilty/case_intelligence/retrieval/temporal.py` (reusing `provenance/time.py` from `ING-008` and delegating all candidate retrieval to `PermissionAwareRetrievalService`).

Modules added / changed:
- Added `backend/yourguilty/case_intelligence/retrieval/temporal.py` — `TimeWindow`, `TemporalMatch`, `TemporalHit`, `TemporalResponse` (no exclusion counts/reasons), and `TemporalRetriever`. Supports `[start, end]` or `target ± tolerance_seconds`, `include_displayed`, `min_confidence`, `match_time_of_day`, `filter_unmatched`, and deterministic boost ordering. Parses `time_model` payload bundles (`time_model_from_storage` + `resolve_time_correction`) or falls back to `extract_times(..., default_tz="UTC")`, always keeping `displayed_time` and `corrected_time` side by side.
- Updated `backend/yourguilty/case_intelligence/retrieval/__init__.py` — exported temporal public symbols.
- Added `backend/tests/test_rag_temporal.py` — 10 tests covering `21:30` retrieval including offset-corrected CCTV (`21:45` displayed, `+900s` offset → `21:30` corrected), `min_confidence` and `include_displayed=False`, `filter_unmatched=False` ranking boost, unauthorized spectator empty response, and invalid `TimeWindow` validation.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 116 files, 492 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short tests/test_rag_temporal.py tests/test_rag_retrieval_service.py tests/test_provenance_time.py` → `33 passed in 2.94s` (10 temporal + 4 retrieval service + 19 provenance time tests).

Acceptance criteria:
- [x] Retrieves passages around 21:30 including offset-corrected CCTV (`test_retrieves_2130_including_offset_corrected_cctv`: returns both direct `21:30` log and `21:45` CCTV corrected by `+900s` to `21:30` with both timestamps preserved side by side).

Deviations from spec:
- Implemented in `backend/yourguilty/case_intelligence/retrieval/temporal.py` (matching existing `retrieval/` package layout).

Open issues / follow-ups:
- `TASK-RAG-010` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Next unblocked Phase 04 tasks: `TASK-RAG-011` (*Claim ledger service*) and `TASK-RAG-013` (*Context assembly, citations and quote verification*).
