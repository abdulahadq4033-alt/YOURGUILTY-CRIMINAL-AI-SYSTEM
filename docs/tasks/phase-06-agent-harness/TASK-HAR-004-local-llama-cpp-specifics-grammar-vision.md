# TASK-HAR-004: Local llama.cpp specifics (grammar, vision)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Grammar-constrained JSON and optional vision for local models.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-003](../phase-06-agent-harness/TASK-HAR-003-openai-compatible-provider-adapter.md)

## Implementation Steps
1. Derive grammar from JSON schema
2. Handle model start/health
3. Document flags verified during task

## Expected Files / Modules
backend/yourguilty/providers/local.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Valid structured output on a local model for a sample schema

## Testing Requirements
Integration test marked local-only. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
