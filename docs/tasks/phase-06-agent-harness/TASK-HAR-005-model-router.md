# TASK-HAR-005: Model router

Status: NOT_STARTED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Static benchmark routing and interactive fallback chains.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-003](../phase-06-agent-harness/TASK-HAR-003-openai-compatible-provider-adapter.md)

## Implementation Steps
1. Implement profile resolution by role/task
2. Fallback only when mode=interactive
3. Record fallbacks

## Expected Files / Modules
backend/yourguilty/providers/router.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Benchmark mode never falls back
- [ ] Fallback events logged

## Testing Requirements
Router tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
