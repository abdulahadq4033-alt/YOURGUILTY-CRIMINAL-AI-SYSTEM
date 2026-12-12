# TASK-RAG-008: Permission-aware retrieval service

Status: NOT_STARTED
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
- [ ] INV-01/02/11 tests pass
- [ ] No direct index access from agents (import rule)

## Testing Requirements
Canary leak tests across dense/sparse/rerank outputs. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
