# TASK-RAG-012: Claim-oriented retrieval (support/contradict/contextualize)

Status: NOT_STARTED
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
- [ ] Contradict intent finds the planted counter-evidence on golden case
- [ ] No unauthorized passages

## Testing Requirements
Retrieval metrics on labeled claims. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
