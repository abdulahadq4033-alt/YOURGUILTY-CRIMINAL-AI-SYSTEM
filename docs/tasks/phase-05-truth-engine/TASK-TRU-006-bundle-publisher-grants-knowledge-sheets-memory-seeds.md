# TASK-TRU-006: Bundle publisher: grants, knowledge sheets, memory seeds

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Publish only authorized information per principal.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-002](../phase-05-truth-engine/TASK-TRU-002-truth-store-implementation-and-isolation-tests.md), [TASK-DB-004](../phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md), [TASK-DB-011](../phase-02-database/TASK-DB-011-seed-fixtures-for-the-golden-case-skeleton.md)

## Implementation Steps
1. Write evidence rows and initial grants
2. Generate witness/suspect knowledge sheets without truth relations
3. Seed lawyer workspaces; write publication_log

## Expected Files / Modules
backend/yourguilty/truth/publish.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Sheets contain no relation_to_truth/motive fields
- [ ] Principals can only read their initial grants

## Testing Requirements
Canary tests on published artifacts. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
