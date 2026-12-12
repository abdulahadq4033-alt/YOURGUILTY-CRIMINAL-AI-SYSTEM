# TASK-RAG-003: Qdrant setup and scoped collection manager

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: LARGE

## Objective
Implement the scoping strategy (per-scope collections vs mandatory scope_key filter) after a leak test.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-FND-006](../phase-01-foundation/TASK-FND-006-docker-compose-for-postgres-and-qdrant.md), [TASK-RAG-001](../phase-04-rag/TASK-RAG-001-chunk-locator-and-citation-schemas.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Prototype both strategies
2. Leak-test with canaries and decide; record ADR
3. Implement ScopeManager (create, copy-on-disclosure, delete)

## Expected Files / Modules
backend/yourguilty/case_intelligence/index/qdrant_index.py, scope.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No query path exists without server-injected scope
- [ ] Copy-on-disclosure is an audited operation
- [ ] Decision documented

## Testing Requirements
Leak tests with two principals. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
