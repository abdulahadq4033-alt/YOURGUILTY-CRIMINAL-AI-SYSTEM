# TASK-TST-009: Observability: choose and deploy one tracer

Status: NOT_STARTED
Priority: LOW
Phase: 13
Scope: OPTIONAL
Estimated Complexity: MEDIUM

## Objective
Decide Langfuse vs Phoenix (license/ops) and integrate.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-HAR-013](../phase-06-agent-harness/TASK-HAR-013-tracing-integration-with-redaction.md), [TASK-TRL-001](../phase-10-trial-integration/TASK-TRL-001-end-to-end-trial-runner-on-the-golden-case.md)

## Implementation Steps
1. Compare against ADR-014 criteria incl. licenses verified in AUD-003
2. Deploy chosen tracer
3. Validate redaction

## Expected Files / Modules
infra/observability/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Traces show hashes for private content

## Testing Requirements
Canary scan. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
