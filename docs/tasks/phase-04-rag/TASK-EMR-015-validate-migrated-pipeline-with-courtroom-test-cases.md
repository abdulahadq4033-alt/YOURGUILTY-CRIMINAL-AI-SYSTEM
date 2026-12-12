# TASK-EMR-015: Validate migrated pipeline with courtroom test cases

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Run the golden case through ported ingest+retrieval and compare to expectations.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-EMR-013](../phase-04-rag/TASK-EMR-013-integrate-migrated-retrieval-with-permissionservice.md), [TASK-EMR-014](../phase-04-rag/TASK-EMR-014-implement-provenance-on-migrated-chunks.md), [TASK-TRU-007](../phase-05-truth-engine/TASK-TRU-007-golden-case-validation-and-publication-end-to-end.md)

## Implementation Steps
1. Run RAG-019 queries
2. Record regressions vs adapted EMR behavior
3. Write migration report

## Expected Files / Modules
docs/integration/MIGRATION_REPORT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Report lists what works, what was rebuilt, remaining gaps

## Testing Requirements
RAG-019 suite passes. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
