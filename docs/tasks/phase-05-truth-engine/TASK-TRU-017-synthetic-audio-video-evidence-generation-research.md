# TASK-TRU-017: Synthetic audio/video evidence generation research

Status: NOT_STARTED
Priority: LOW
Phase: 5
Scope: RESEARCH
Estimated Complexity: MEDIUM

## Objective
Evaluate feasibility/cost of generating consistent audio/video evidence.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-011](../phase-05-truth-engine/TASK-TRU-011-evidence-renderers-from-facts.md)

## Implementation Steps
1. List candidate approaches and licenses (UNVERIFIED until checked)
2. Prototype one audio sample from a statement
3. Recommend adopt/skip

## Expected Files / Modules
docs/audit/SYNTHETIC_MEDIA.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Recommendation with measured quality/cost

## Testing Requirements
Prototype outputs stored small. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
