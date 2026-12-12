# TASK-GOV-006: EvidenceIntegrityValidator

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Verify refs, locators and quotes.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-004](../phase-07-governance/TASK-GOV-004-authorizationengine.md), [TASK-RAG-013](../phase-04-rag/TASK-RAG-013-context-assembly-citations-and-quote-verification.md)

## Implementation Steps
1. Resolve refs in authorized set
2. Validate locators
3. Verify quotes via CitationVerifier

## Expected Files / Modules
backend/yourguilty/governance/integrity.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Fabricated quote/ID rejected

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
