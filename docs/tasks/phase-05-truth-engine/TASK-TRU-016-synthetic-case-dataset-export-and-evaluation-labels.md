# TASK-TRU-016: Synthetic case dataset export and evaluation labels

Status: NOT_STARTED
Priority: MEDIUM
Phase: 5
Scope: POST_MVP
Estimated Complexity: SMALL

## Objective
Export bundles with labels per the dataset spec.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-014](../phase-05-truth-engine/TASK-TRU-014-case-consistency-orchestration-deterministic-gate-llm-adviso.md)

## Implementation Steps
1. Write exporter
2. Validate directory layout
3. Document dataset card

## Expected Files / Modules
backend/yourguilty/truth/export.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Export matches spec; truth/ folder excluded from agent-mounted paths

## Testing Requirements
Layout tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
