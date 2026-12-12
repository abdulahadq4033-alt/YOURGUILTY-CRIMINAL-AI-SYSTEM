# TASK-RAG-016: Contradiction detection: deterministic checks and LLM candidates

Status: NOT_STARTED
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
- [ ] Detects planted contradictions on golden case
- [ ] LLM output never auto-final

## Testing Requirements
Recall/precision on planted set. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
