# TASK-TST-006: Malicious PDF and corrupt media suite

Status: NOT_STARTED
Priority: MEDIUM
Phase: 13
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
End-to-end hostile inputs through agents.

## Technical Context
Testing and hardening (evaluation/*.md, governance/SECURITY_POLICIES.md). Related documents: evaluation/*.md, governance/SECURITY_POLICIES.md.

## Dependencies
[TASK-ING-015](../phase-03-evidence-ingestion/TASK-ING-015-corrupt-and-malicious-file-handling-tests.md), [TASK-HAR-010](../phase-06-agent-harness/TASK-HAR-010-guardrails-untrusted-text-handling-and-output-scanning.md)

## Implementation Steps
1. Injection PDFs in evidence
2. Corrupt video/audio fixtures
3. Assert behavior unchanged

## Expected Files / Modules
backend/tests/security/test_hostile.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No policy/tool change from evidence text

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update evaluation/*.md, governance/SECURITY_POLICIES.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Tests must not weaken invariants; evals may cost money, run manually.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
