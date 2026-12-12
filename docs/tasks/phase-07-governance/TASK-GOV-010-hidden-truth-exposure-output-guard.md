# TASK-GOV-010: Hidden-truth exposure output guard

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: SMALL

## Objective
Block outputs containing truth canaries or truth-only identifiers.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-HAR-010](../phase-06-agent-harness/TASK-HAR-010-guardrails-untrusted-text-handling-and-output-scanning.md), [TASK-TRU-002](../phase-05-truth-engine/TASK-TRU-002-truth-store-implementation-and-isolation-tests.md)

## Implementation Steps
1. Load canary set from truth module via safe interface (hashes only)
2. Integrate in guardrails and semantic stage
3. Alert logging

## Expected Files / Modules
backend/yourguilty/governance/truth_guard.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Canary in an agent output is rejected

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
