# TASK-RAG-017: Graph-based retrieval (NetworkX)

Status: NOT_STARTED
Priority: LOW
Phase: 4
Scope: POST_MVP
Estimated Complexity: MEDIUM

## Objective
Per-principal relationship graph for entity/event queries.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-011](../phase-04-rag/TASK-RAG-011-claim-ledger-service.md)

## Implementation Steps
1. Build graph from visible claims/entities
2. Add graph query tool
3. Cache per principal+version

## Expected Files / Modules
backend/yourguilty/case_intelligence/graph/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Graph contains only authorized nodes
- [ ] Queries return cited paths

## Testing Requirements
Leak test on graph builder. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
