# TASK-EMR-006: Audit reranking implementation

Status: NOT_STARTED
Priority: MEDIUM
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Identify reranker model, interface, performance. REQUIRES EMR source.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md. This task requires the EMR repository path/source; if unavailable, set status BLOCKED and report.

## Dependencies
[TASK-EMR-001](../phase-00-repository-audit/TASK-EMR-001-locate-and-inspect-the-emr-repository.md)

## Implementation Steps
1. Inspect reranker code
2. Record model, batch size, latency if measured
3. Compare to BGE Reranker v2-M3 plan

## Expected Files / Modules
docs/integration/EMR_COMPONENT_AUDIT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Reranker interface documented
- [ ] Performance data or UNVERIFIED

## Testing Requirements
n/a (audit). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
