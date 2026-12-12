# TASK-TRU-015: Solvability check

Status: NOT_STARTED
Priority: LOW
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Ensure culprit is determinable from combined evidence but not from a single item.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-012](../phase-05-truth-engine/TASK-TRU-012-contradiction-planner-and-registry.md)

## Implementation Steps
1. Model evidence-to-fact entailments
2. Compute minimal evidence sets
3. Fail trivial or unsolvable cases

## Expected Files / Modules
backend/yourguilty/truth/validators/solvability.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Golden case classified solvable-nontrivial

## Testing Requirements
Unit tests on toy cases. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
