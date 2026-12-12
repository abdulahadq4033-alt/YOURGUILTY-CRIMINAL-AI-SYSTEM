# TASK-TRU-013: Round-trip extraction consistency check

Status: NOT_STARTED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Extract claims from rendered documents and match to truth facts.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-011](../phase-05-truth-engine/TASK-TRU-011-evidence-renderers-from-facts.md), [TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md)

## Implementation Steps
1. Claim extraction on rendered artifacts
2. Match to fact ids
3. Report unmatched claims as generation bugs

## Expected Files / Modules
backend/yourguilty/truth/validators/roundtrip.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Injected fabricated sentence is flagged

## Testing Requirements
Mutation test. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
