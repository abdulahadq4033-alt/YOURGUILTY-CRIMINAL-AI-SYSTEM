# TASK-HAR-002: Provider interface, model registry and provider-leak lint

Status: NOT_STARTED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
StructuredGenerator protocol and models.yaml loader; forbid provider code outside providers/.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md), [TASK-AUD-007](../phase-00-repository-audit/TASK-AUD-007-probe-model-provider-capabilities.md)

## Implementation Steps
1. Implement protocol and request/result models
2. Load capability registry
3. Lint/test: no provider SDK imports or provider-name branches outside providers/

## Expected Files / Modules
backend/yourguilty/providers/interface.py, registry.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Agent modules depend only on the protocol
- [ ] Lint failure demonstrated

## Testing Requirements
Architecture test. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
