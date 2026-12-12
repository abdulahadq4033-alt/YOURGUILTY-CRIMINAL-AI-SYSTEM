# TASK-RAG-004: Scoped lexical index (BM25 or Qdrant sparse)

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Keyword retrieval with identical scoping rules.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-003](../phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md)

## Implementation Steps
1. Choose implementation by prototype
2. Index exact names/dates/exhibit numbers
3. Share ScopeManager rules

## Expected Files / Modules
backend/yourguilty/case_intelligence/index/lexical.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Exact tokens (e.g., 21:30, Exhibit P-4) retrievable
- [ ] Scoped identically to dense

## Testing Requirements
Lexical leak test + exact-match tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
