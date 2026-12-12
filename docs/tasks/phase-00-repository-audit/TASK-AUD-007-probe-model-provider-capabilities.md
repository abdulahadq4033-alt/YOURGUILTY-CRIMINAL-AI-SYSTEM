# TASK-AUD-007: Probe model provider capabilities

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Fill models.yaml with measured capabilities for Groq, xAI and the local llama.cpp server.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-002](../phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md)

## Implementation Steps
1. Create a probe script (structured output, tool calls, image input, context limit, latency)
2. Run probes with owner-supplied keys; never commit keys
3. Record results and rate limits; update providers/MODEL_PROVIDERS.md

## Expected Files / Modules
scripts/probe_providers.py, config/models.yaml, docs/audit/PROVIDER_PROBE.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Each capability is yes/no/partial with evidence
- [ ] Keys read from environment only
- [ ] Failures recorded not hidden

## Testing Requirements
Probe runs against a mock server in tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
