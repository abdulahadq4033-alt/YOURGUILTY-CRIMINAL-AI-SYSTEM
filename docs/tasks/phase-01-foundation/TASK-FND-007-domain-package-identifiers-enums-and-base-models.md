# TASK-FND-007: Domain package: identifiers, enums and base models

Status: NOT_STARTED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Shared pure types: typed IDs, Phase, Role, ActionType, MediaType, AccessLabel, Locator, TimeSet, Provenance.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md)

## Implementation Steps
1. Implement ID helpers with prefixes
2. Implement enums and Pydantic base models per docs
3. Forbid I/O in the domain package

## Expected Files / Modules
backend/yourguilty/domain/*.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Models match schemas in docs (rag/EVIDENCE_PROVENANCE.md, governance docs)
- [ ] domain imports nothing from other packages

## Testing Requirements
Unit tests for validation and serialization. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
