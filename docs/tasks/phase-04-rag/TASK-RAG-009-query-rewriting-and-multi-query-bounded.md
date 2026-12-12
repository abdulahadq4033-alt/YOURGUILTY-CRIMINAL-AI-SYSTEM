# TASK-RAG-009: Query rewriting and multi-query (bounded)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Planner turns vague agent queries into ≤4 queries within budget.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md), [TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md)

## Implementation Steps
1. Implement planner prompt+schema
2. Deterministic fallback to original query
3. Enforce budgets

## Expected Files / Modules
backend/yourguilty/case_intelligence/retrieve/planner.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] At most one planning call and three rounds
- [ ] Vague query yields relevant sub-queries on golden case

## Testing Requirements
Prompt regression cases. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
