# TASK-AUD-004: Verify dataset access and schemas (no bulk download)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 0
Scope: RESEARCH
Estimated Complexity: MEDIUM

## Objective
Confirm actual schemas, splits, access gates and licenses of Open India Law, IL-PCSR and ILDC using dataset cards and small samples only.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. Accept gated terms only if the owner approves; otherwise document as blocked
2. Load only a few rows/one shard to confirm field names
3. Update DATASETS_AND_KNOWLEDGE_SOURCES.md

## Expected Files / Modules
docs/DATASETS_AND_KNOWLEDGE_SOURCES.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Schema fields match actual sample rows
- [ ] Download size per sample recorded
- [ ] Licenses re-confirmed

## Testing Requirements
Sample-row snapshots stored under docs/audit/samples/ (tiny). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
