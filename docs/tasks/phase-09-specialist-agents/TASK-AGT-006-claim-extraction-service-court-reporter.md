# TASK-AGT-006: Claim extraction service (Court Reporter)

Status: NOT_STARTED
Priority: HIGH
Phase: 9
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
LLM-assisted claim extraction with validation.

## Technical Context
Specialist agents (agents/*.md). Related documents: agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md.

## Dependencies
[TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md), [TASK-RAG-011](../phase-04-rag/TASK-RAG-011-claim-ledger-service.md)

## Implementation Steps
1. Prompt + schema
2. Validate quote spans/entities
3. Persist to ledger

## Expected Files / Modules
backend/yourguilty/agents/court_reporter.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Failed extraction flagged not dropped

## Testing Requirements
Tests on golden transcripts. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Retrieval policy per role; deception is a case attribute; no direct agent-to-agent calls.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
