# TASK-EMR-013: Integrate migrated retrieval with PermissionService

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: SMALL

## Objective
Ensure migrated modules are reachable only through the permission-aware service.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-EMR-012](../phase-04-rag/TASK-EMR-012-adapt-retrieval-for-case-level-isolation.md), [TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md)

## Implementation Steps
1. Remove public entry points that bypass RAG-008
2. Add import rules
3. Run leak suite

## Expected Files / Modules
backend/yourguilty/case_intelligence/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Leak suite green
- [ ] No bypass path

## Testing Requirements
Import-linter + leak tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
