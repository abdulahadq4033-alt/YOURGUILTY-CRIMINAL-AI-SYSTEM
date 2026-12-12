# TASK-EMR-011: Migrate generic document-ingestion utilities

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Port category-A modules into case_intelligence behind the new interfaces. REQUIRES EMR source.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md. This task requires the EMR repository path/source; if unavailable, set status BLOCKED and report.

## Dependencies
[TASK-EMR-010](../phase-00-repository-audit/TASK-EMR-010-define-yourguilty-migration-interfaces.md), [TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md)

## Implementation Steps
1. Copy audited modules with attribution (EMR_ORIGIN.md)
2. Remove medical terms and globals
3. Adapt tests to new interfaces

## Expected Files / Modules
backend/yourguilty/case_intelligence/ingest/ (adapted)
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Adapted tests pass
- [ ] No import of EMR code or EMR DB
- [ ] License notes recorded

## Testing Requirements
Ported tests + new fixture tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
