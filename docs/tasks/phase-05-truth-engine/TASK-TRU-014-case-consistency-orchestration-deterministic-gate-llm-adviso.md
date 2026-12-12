# TASK-TRU-014: Case consistency orchestration (deterministic gate + LLM advisory)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Single entry point to validate a generated case.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-005](../phase-05-truth-engine/TASK-TRU-005-reference-integrity-and-perception-feasibility-validators.md), [TASK-TRU-013](../phase-05-truth-engine/TASK-TRU-013-round-trip-extraction-consistency-check.md)

## Implementation Steps
1. Run deterministic validators first (blocking)
2. Run LLM semantic review (advisory only)
3. Produce a signed validation report

## Expected Files / Modules
backend/yourguilty/truth/validate.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] LLM approval cannot publish a failing case
- [ ] Report archived with the case

## Testing Requirements
Tests with failing deterministic cases. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
