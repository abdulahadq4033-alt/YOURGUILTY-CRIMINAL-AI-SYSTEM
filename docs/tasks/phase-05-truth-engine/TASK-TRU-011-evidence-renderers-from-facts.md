# TASK-TRU-011: Evidence renderers from facts

Status: NOT_STARTED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Render PDFs/text/images from structured facts with flavor-only freedom.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-008](../phase-05-truth-engine/TASK-TRU-008-llm-skeleton-generator-events-entities-places.md)

## Implementation Steps
1. Templates per source type
2. LLM prose constrained to fact IDs
3. Embed origin ids in metadata (not in rendered text)

## Expected Files / Modules
backend/yourguilty/truth/generate/render.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Every factual sentence maps to a fact id or flavor whitelist
- [ ] Files ingestible by phase 03

## Testing Requirements
Round-trip tests (TRU-013). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
