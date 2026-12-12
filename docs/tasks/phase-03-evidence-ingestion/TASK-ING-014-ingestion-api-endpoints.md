# TASK-ING-014: Ingestion API endpoints

Status: NOT_STARTED
Priority: MEDIUM
Phase: 3
Scope: MVP
Estimated Complexity: SMALL

## Objective
Upload and job-status endpoints.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-003](../phase-03-evidence-ingestion/TASK-ING-003-ingestion-job-runner-and-status-machine.md), [TASK-FND-003](../phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md)

## Implementation Steps
1. Implement endpoints per api/API_CONTRACTS.md
2. Authorize by case owner
3. Return job ids

## Expected Files / Modules
backend/yourguilty/api/routes/evidence.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Upload creates a job
- [ ] Unauthorized access gets the uniform response

## Testing Requirements
API tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
