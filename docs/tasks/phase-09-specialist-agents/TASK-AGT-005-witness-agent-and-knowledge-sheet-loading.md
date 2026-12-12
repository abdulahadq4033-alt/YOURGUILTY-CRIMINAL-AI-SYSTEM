# TASK-AGT-005: Witness agent and knowledge-sheet loading

Status: NOT_STARTED
Priority: HIGH
Phase: 9
Scope: MVP
Estimated Complexity: LARGE

## Objective
Witness instances with restricted retrieval.

## Technical Context
Specialist agents (agents/*.md). Related documents: agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md.

## Dependencies
[TASK-HAR-014](../phase-06-agent-harness/TASK-HAR-014-harness-integration-test-with-fake-model.md), [TASK-GOV-011](../phase-07-governance/TASK-GOV-011-governance-test-suite.md), [TASK-ORC-011](../phase-08-orchestration/TASK-ORC-011-scripted-fake-agents-and-orchestration-test-suite.md), [TASK-RAG-014](../phase-04-rag/TASK-RAG-014-agent-retrieval-policies.md), [TASK-TRU-006](../phase-05-truth-engine/TASK-TRU-006-bundle-publisher-grants-knowledge-sheets-memory-seeds.md)

## Implementation Steps
1. Sheet loader
2. restricted_self index per witness
3. give_testimony schema

## Expected Files / Modules
backend/yourguilty/agents/witness/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Witness cannot retrieve case-wide data

## Testing Requirements
Boundary tests (with AGT-007). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Retrieval policy per role; deception is a case attribute; no direct agent-to-agent calls.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
