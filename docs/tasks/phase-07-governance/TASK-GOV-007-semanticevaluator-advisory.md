# TASK-GOV-007: SemanticEvaluator (advisory)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 7
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
LLM review flagging unsupported assertions; hard categories configurable.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-006](../phase-07-governance/TASK-GOV-006-evidenceintegrityvalidator.md), [TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md)

## Implementation Steps
1. Prompt+schema
2. Warnings attached to validation records
3. Hard-block only for configured categories

## Expected Files / Modules
backend/yourguilty/governance/semantic.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Advisory output never commits an action

## Testing Requirements
Tests with mock model. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
