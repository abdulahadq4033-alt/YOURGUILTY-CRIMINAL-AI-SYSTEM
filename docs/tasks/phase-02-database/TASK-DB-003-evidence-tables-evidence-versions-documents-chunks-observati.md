# TASK-DB-003: Evidence tables: evidence, versions, documents, chunks, observations

Status: NOT_STARTED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Store evidence with immutable versions and provenance fields.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-002](../phase-02-database/TASK-DB-002-core-tables-users-cases-characters-agents.md)

## Implementation Steps
1. Models for evidence, evidence_versions (separate timestamps), documents, extracted_chunks
2. Migration + indexes
3. Constraint: version immutable after creation

## Expected Files / Modules
backend/yourguilty/store/models/evidence.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Separate columns for recorded/document/uploaded/extracted times
- [ ] sha256 unique per case version

## Testing Requirements
Tests: update of immutable fields rejected. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
