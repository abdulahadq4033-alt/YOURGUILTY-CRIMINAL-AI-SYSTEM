# TASK-TRU-007: Golden case validation and publication end to end

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: SMALL

## Objective
Gate G2: validate and publish the golden case.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-003](../phase-05-truth-engine/TASK-TRU-003-hand-authored-golden-case-data-files.md), [TASK-TRU-005](../phase-05-truth-engine/TASK-TRU-005-reference-integrity-and-perception-feasibility-validators.md), [TASK-TRU-006](../phase-05-truth-engine/TASK-TRU-006-bundle-publisher-grants-knowledge-sheets-memory-seeds.md)

## Implementation Steps
1. Run validators
2. Publish into test DB
3. Run canary scan across published data

## Expected Files / Modules
backend/tests/truth/test_golden_case.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] All validators pass
- [ ] Zero canary leaks
- [ ] Truth unreachable from agent modules

## Testing Requirements
Test suite green. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
