# TASK-TST-004: Provider outage and retry tests

Status: NOT_STARTED
Priority: MEDIUM
Phase: 13
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Simulate timeouts, 5xx, rate limits.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-HAR-012](../phase-06-agent-harness/TASK-HAR-012-model-call-logging-and-cassette-record-replay.md), [TASK-ORC-010](../phase-08-orchestration/TASK-ORC-010-checkpointer-recovery-timeouts-and-duplicate-protection.md)

## Implementation Steps
1. Fault-injection mock provider
2. Assert pause/resume without duplicate events
3. Benchmark-mode no-fallback check

## Expected Files / Modules
backend/tests/resilience/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No duplicate events; trial resumable

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
