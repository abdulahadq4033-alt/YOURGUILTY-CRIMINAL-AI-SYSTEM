# TASK-HAR-012: Model-call logging and cassette record/replay

Status: NOT_STARTED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Record every call; replay for deterministic runs.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-DB-013](../phase-02-database/TASK-DB-013-model-call-log-and-cassette-storage-tables.md), [TASK-HAR-003](../phase-06-agent-harness/TASK-HAR-003-openai-compatible-provider-adapter.md)

## Implementation Steps
1. Hash requests; store responses in cassette store
2. Replay mode with strict miss behavior
3. Redaction rules

## Expected Files / Modules
backend/yourguilty/harness/cassettes.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Replay yields identical outputs
- [ ] Missing cassette in replay mode fails loudly

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
