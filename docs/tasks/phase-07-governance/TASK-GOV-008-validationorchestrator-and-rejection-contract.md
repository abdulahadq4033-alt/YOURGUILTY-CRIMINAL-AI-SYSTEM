# TASK-GOV-008: ValidationOrchestrator and rejection contract

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Run pipeline and persist validation records.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-002](../phase-07-governance/TASK-GOV-002-actionschemavalidator.md), [TASK-GOV-004](../phase-07-governance/TASK-GOV-004-authorizationengine.md), [TASK-GOV-005](../phase-07-governance/TASK-GOV-005-proceduralruleengine.md), [TASK-GOV-006](../phase-07-governance/TASK-GOV-006-evidenceintegrityvalidator.md)

## Implementation Steps
1. Stage runner
2. Persist validation_records
3. Rejection model with codes and hints

## Expected Files / Modules
backend/yourguilty/governance/orchestrator.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Stages run in order; first blocking failure stops

## Testing Requirements
Pipeline tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
