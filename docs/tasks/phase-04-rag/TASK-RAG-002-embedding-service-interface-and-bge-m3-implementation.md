# TASK-RAG-002: Embedding service interface and BGE-M3 implementation

Status: NOT_STARTED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Embedder behind an interface with batching and device selection.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-AUD-002](../phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md), [TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Define EmbeddingService
2. Implement BGE-M3 (dense; sparse optional)
3. Record model version and dimension in index metadata

## Expected Files / Modules
backend/yourguilty/case_intelligence/embed/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Embeddings deterministic for same input
- [ ] Dimension recorded; mismatch raises

## Testing Requirements
Unit tests with small model or mock. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
