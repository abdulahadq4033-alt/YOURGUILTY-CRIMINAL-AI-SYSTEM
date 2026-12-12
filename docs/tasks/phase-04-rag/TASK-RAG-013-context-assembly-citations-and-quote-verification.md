# TASK-RAG-013: Context assembly, citations and quote verification

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Build prompt-ready context with verified citations.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md)

## Implementation Steps
1. Neighbor expansion and header prefix
2. Citation builder with ≤200-char quotes
3. Verify quote ∈ source after normalization

## Expected Files / Modules
backend/yourguilty/case_intelligence/context/assemble.py, citations.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Fabricated quote fails verification
- [ ] Derived passages flagged with confidence

## Testing Requirements
Unit tests; OCR tolerance tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
