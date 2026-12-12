# TASK-EMR-005: Audit hybrid retrieval and BM25

Status: NOT_STARTED
Priority: MEDIUM
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Verify how keyword and semantic results are combined and filtered. REQUIRES EMR source.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md. This task requires the EMR repository path/source; if unavailable, set status BLOCKED and report.

## Dependencies
[TASK-EMR-001](../phase-00-repository-audit/TASK-EMR-001-locate-and-inspect-the-emr-repository.md)

## Implementation Steps
1. Inspect BM25 implementation and fusion logic
2. Check metadata filtering and any global state
3. Record gaps versus RRF + scoped indexes

## Expected Files / Modules
docs/integration/EMR_COMPONENT_AUDIT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Fusion method identified
- [ ] Single-tenant assumptions listed

## Testing Requirements
n/a (audit). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
