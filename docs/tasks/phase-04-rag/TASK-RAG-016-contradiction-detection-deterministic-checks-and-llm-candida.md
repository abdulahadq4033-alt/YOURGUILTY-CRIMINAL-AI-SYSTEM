# TASK-RAG-016: Contradiction detection: deterministic checks and LLM candidates

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: LARGE

## Objective
Detect contradictions on structured claims; propose semantic candidates labeled as LLM-assessed.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-011](../phase-04-rag/TASK-RAG-011-claim-ledger-service.md), [TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md)

## Implementation Steps
1. Deterministic rules (same subject/predicate different object, time/place conflicts with offsets)
2. LLM candidate generator with citations
3. Report disagreements between rule and LLM

## Expected Files / Modules
backend/yourguilty/case_intelligence/claims/contradictions.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Detects planted contradictions on golden case
- [x] LLM output never auto-final

## Testing Requirements
Recall/precision on planted set. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented deterministic contradiction detection (`object_conflict`, `place_conflict`, `time_conflict` with offset adjustment), advisory LLM candidate generation via `StructuredOutputEngine` (structurally locked to `is_final=False`), `INV-05` label intersection, and rule-vs-LLM disagreement reporting.

- **Files changed:**
  - `backend/yourguilty/case_intelligence/claims/contradictions.py`: Added `StructuredClaim`, `ContradictionFinding` (model validator rejects `assessed_by=LLM` with `is_final=True`), `ContradictionDisagreement`, `ContradictionReport`, `detect_rule_contradictions`, `propose_llm_contradictions` (drops unknown claim IDs and unauthorized citations), and `compare_contradictions`.
  - `backend/yourguilty/case_intelligence/claims/__init__.py`: Re-exported contradiction symbols.
  - `backend/tests/test_rag_contradictions.py`: Verified all 3 planted `golden_001` contradiction patterns (including `+300s` `CAM-02` clock-offset resolution), `INV-05` label intersection, `is_final=True` rejection on LLM findings, citation stripping, and disagreement reporting.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (154 files, 750 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_rag_contradictions.py tests/test_rag_claim_ledger.py` → `6 passed in 1.60s`.
- **Deviations:** None.
- **Open issues:** None. **All Phase 04 MVP tasks are now `COMPLETED` (`15 / 15` MVP)!**
