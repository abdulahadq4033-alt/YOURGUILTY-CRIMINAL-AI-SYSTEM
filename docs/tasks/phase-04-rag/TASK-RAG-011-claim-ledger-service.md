# TASK-RAG-011: Claim ledger service

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Persist claims and links with label rules and status transitions.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-DB-006](../phase-02-database/TASK-DB-006-claims-and-timeline-tables.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Implement create/link/status update
2. Compute label = intersection of sources
3. Emit events on status change

## Expected Files / Modules
backend/yourguilty/case_intelligence/claims/ledger.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Contradiction visible only to principals who see both sources
- [x] Status changes recorded with provenance

## Testing Requirements
Unit tests incl. visibility cases. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Claim ledger service with strict source-intersection labels, leak-free principal views, and append-only status-change provenance events in `backend/yourguilty/case_intelligence/claims/ledger.py`, backed by `backend/yourguilty/store/repositories/claims.py`.

Modules added / changed:
- Added `backend/yourguilty/store/repositories/claims.py` — `ClaimRepository` encapsulating ORM access for `claims`, `claim_evidence`, case checks, and append-only `trial_events` entries with monotonic `seq` and idempotency keys. Exported from `store/repositories/__init__.py`.
- Added `backend/yourguilty/case_intelligence/claims/ledger.py` & `__init__.py` — `ClaimLedgerError`, `ClaimRecord`, `ClaimEvidenceRecord`, `ClaimStatusChange`, `PrincipalClaimView`, and `ClaimLedgerService` (`create_claim`, `link_evidence`, `update_status`, `get_claim_view`, `list_claims_for_principal`, `list_contradictions_for_principal`). `visible_status` is derived strictly from visible links so hidden contradictions never leak through claim status.
- Added `backend/tests/test_rag_claim_ledger.py` — 4 tests verifying source-intersection labels, contradiction visibility only when both sources are visible (including post-disclosure flip and no status leakage to defense/jury), label-scoped status-change provenance events in `trial_events`, and cross-case/spectator/validation guards.
- Updated `docs/rag/CLAIM_LEDGER.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 119 files, 513 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `516 passed, 4 skipped, 1 warning in 26.94s` (4 skips = opt-in live Postgres tests)

Acceptance criteria:
- [x] Contradiction visible only to principals who see both sources (`test_contradiction_visible_only_when_both_sources_visible`: defense and jury see neither the private contradiction link nor `CONTRADICTED` status until disclosure).
- [x] Status changes recorded with provenance (`test_status_changes_record_label_scoped_provenance_events`: immutable `claim_status_changed` event written to `trial_events` on the claim's channel/scope with previous/new status, actor, reason, and trigger event ID).

Deviations from spec:
- Reuses `DB-006` enums (`ClaimStatus`: `asserted`/`supported`/`contradicted`/`unproven`; `ClaimAssessment`: `rule`/`llm`) rather than adding a migration for `contested`/`withdrawn`/`agent_asserted`.

Open issues / follow-ups:
- `TASK-RAG-011` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Once `COMPLETED`, `TASK-RAG-012` (*Claim-oriented retrieval*) is unblocked; `TASK-RAG-013` (*Context assembly, citations and quote verification*) is already unblocked.
