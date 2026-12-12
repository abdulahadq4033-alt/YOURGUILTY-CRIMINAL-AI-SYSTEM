# TASK-AUD-008: Resolve blocking open decisions for the MVP

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Record owner decisions on ADR-020 (PyMuPDF AGPL), jury default, spectator mode, in-process worker vs Redis.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-003](../phase-00-repository-audit/TASK-AUD-003-verify-licenses-versions-and-install-needs-of-listed-reposit.md), [TASK-AUD-002](../phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md)

## Implementation Steps
1. Prepare options with consequences for each open decision
2. Owner selects; update ARCHITECTURAL_DECISIONS.md statuses
3. Create follow-up tasks if needed

## Expected Files / Modules
docs/ARCHITECTURAL_DECISIONS.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Each decision has status APPROVED/NOT APPROVED with date
- [ ] No code changed

## Testing Requirements
n/a (documentation). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
