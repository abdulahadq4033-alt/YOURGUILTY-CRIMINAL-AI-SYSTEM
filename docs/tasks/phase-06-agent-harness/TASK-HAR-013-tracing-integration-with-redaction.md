# TASK-HAR-013: Tracing integration with redaction

Status: NOT_STARTED
Priority: LOW
Phase: 6
Scope: OPTIONAL
Estimated Complexity: MEDIUM

## Objective
Export spans to one chosen tracer without private content.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-012](../phase-06-agent-harness/TASK-HAR-012-model-call-logging-and-cassette-record-replay.md)

## Implementation Steps
1. Select tracer per ADR-014
2. Exporter sends hashes/ids for private text
3. Docs

## Expected Files / Modules
backend/yourguilty/harness/tracing.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Trace contains no canaries

## Testing Requirements
Canary scan on exported spans. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
