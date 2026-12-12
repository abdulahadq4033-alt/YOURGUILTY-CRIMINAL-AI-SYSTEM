# TASK-RAG-014: Agent retrieval policies

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Implement controlled_record, adversarial_heavy, adversarial_contradiction, investigation_full, restricted_self, record_only.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-012](../phase-04-rag/TASK-RAG-012-claim-oriented-retrieval-support-contradict-contextualize.md), [TASK-RAG-013](../phase-04-rag/TASK-RAG-013-context-assembly-citations-and-quote-verification.md)

## Implementation Steps
1. Policy objects bind techniques, budgets, scope sources
2. Restricted-self index per witness/suspect
3. Register in AgentPolicyRegistry config

## Expected Files / Modules
backend/yourguilty/case_intelligence/policies.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Witness cannot retrieve case-wide data
- [ ] Judge cannot retrieve private evidence

## Testing Requirements
Per-policy leak tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
