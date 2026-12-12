# TASK-TRU-010: Witness and suspect knowledge generation with honesty profiles

Status: NOT_STARTED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Generate knowledge sheets and suspect knowledge from beliefs; prior statements.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-009](../phase-05-truth-engine/TASK-TRU-009-character-profile-and-perception-filter-generator.md)

## Implementation Steps
1. Beliefs → sheets
2. Prior statements generated and checked ⊆ beliefs∪allowed fabrications
3. Honesty/lie targets

## Expected Files / Modules
backend/yourguilty/truth/generate/knowledge.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Statements consistent with sheet
- [ ] Lies only on lie_targets

## Testing Requirements
Consistency tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
