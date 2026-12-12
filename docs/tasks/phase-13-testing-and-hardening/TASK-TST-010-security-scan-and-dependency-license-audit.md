# TASK-TST-010: Security scan and dependency/license audit

Status: NOT_STARTED
Priority: MEDIUM
Phase: 13
Scope: MVP
Estimated Complexity: SMALL

## Objective
Run Semgrep and dependency license review.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-FND-005](../phase-01-foundation/TASK-FND-005-ci-pipeline-tests-lint-boundaries-semgrep.md)

## Implementation Steps
1. Semgrep results triage
2. License report of all runtime deps
3. Update docs

## Expected Files / Modules
docs/audit/SECURITY_SCAN.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No high-severity findings unresolved or documented

## Testing Requirements
CI job. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
