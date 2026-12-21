# TASK-RAG-014: Agent retrieval policies

Status: IN_REVIEW
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Implement controlled_record, adversarial_heavy, adversarial_contradiction, investigation_full, restricted_self, record_only.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-012](../phase-04-rag/TASK-RAG-012-claim-oriented-retrieval-support-contradict-contextualize.md), [TASK-RAG-013](../phase-04-rag/TASK-RAG-013-context-assembly-citations-and-quote-verification.md)

## Implementation Steps
1. Policy objects bind techniques, budgets, scope sources
2. Restricted-self index per witness/suspect
3. Register in AgentPolicyRegistry config

## Expected Files / Modules
backend/yourguilty/case_intelligence/policies.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Witness cannot retrieve case-wide data
- [x] Judge cannot retrieve private evidence

## Testing Requirements
Per-policy leak tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: The six role-bound retrieval policies (`controlled_record`, `adversarial_heavy`, `adversarial_contradiction`, `investigation_full`, `restricted_self`, `record_only`), `RetrievalPolicyRegistry`, and `PolicyEnforcedRetriever` in `backend/yourguilty/case_intelligence/policies.py`.

Modules added / changed:
- Added `backend/yourguilty/case_intelligence/policies.py` — `PolicyViolationError`, `RetrievalPolicyName`, `RetrievalBudget`, `RetrievalPolicy`, `DEFAULT_RETRIEVAL_POLICIES`, `RetrievalPolicyRegistry` (with deterministic `export_config()` ready for `GOV-003`), and `PolicyEnforcedRetriever` (binds role policies, rejects policy escalation/disallowed techniques, clamps budgets, filters hits strictly by policy `allowed_scope_kinds` and own `private:<principal>`, and assembles citation-verified context via `assemble_context`).
- Added `backend/tests/test_rag_policies.py` — 6 tests covering all six policies & config export, witness blocked from case-wide/record/private data, judge blocked from all private evidence, juror restricted to `record` only, role escalation & forbidden technique blocking, and spectator empty context.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 125 files, 557 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `535 passed, 4 skipped, 1 warning in 27.30s` (4 skips = opt-in live Postgres tests)

Acceptance criteria:
- [x] Witness cannot retrieve case-wide data (`test_witness_cannot_retrieve_case_wide_data`: receives only `chk_wit_self`; `CASE-WIDE RECORD`, `JUDGE-REVIEW`, and `CANARY-PROS-PRIVATE` excluded).
- [x] Judge cannot retrieve private evidence (`test_judge_cannot_retrieve_private_evidence`: receives only `chk_rec` and `chk_sub`; `CANARY-PROS-PRIVATE`, `CANARY-JUDGE-PRIVATE`, and `WITNESS-OWN-SHEET` excluded).

Deviations from spec:
- `AgentPolicyRegistry` (`GOV-003`, Phase 07) does not exist yet; `RetrievalPolicyRegistry.export_config()` provides the exact deterministic configuration snapshot ready to wire into `GOV-003`.

Open issues / follow-ups:
- `TASK-RAG-014` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Core MVP RAG pipeline (`RAG-001`–`RAG-014`) is now implemented end-to-end; remaining unblocked Phase 04 MVP tasks depend on Phase 06 (`HAR-006`) or Phase 05 (`TRU-007`) — making **`TASK-TRU-001`** (Truth Engine schemas) or **`TASK-AUD-007`/`TASK-HAR-001`** the ideal next milestone!
