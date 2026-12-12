# TASK-TST-001: Permission-leak suite (all paths)

Status: NOT_STARTED
Priority: HIGH
Phase: 13
Scope: MVP
Estimated Complexity: LARGE

## Objective
Full canary coverage per SECURITY_POLICIES.md leakage table.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-TRL-001](../phase-10-trial-integration/TASK-TRL-001-end-to-end-trial-runner-on-the-golden-case.md)

## Implementation Steps
1. Implement each path test
2. Run on full trial artifacts incl. checkpoints/logs
3. Report coverage matrix

## Expected Files / Modules
backend/tests/security/test_leaks.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Zero leaks across all paths

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
