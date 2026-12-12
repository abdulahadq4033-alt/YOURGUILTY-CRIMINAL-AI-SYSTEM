# TASK-TRU-002: Truth store implementation and isolation tests

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Truth repositories using the truth role only.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-DB-007](../phase-02-database/TASK-DB-007-hidden-truth-schema-role-and-privilege-tests.md), [TASK-TRU-001](../phase-05-truth-engine/TASK-TRU-001-case-bundle-and-truth-package-schemas.md)

## Implementation Steps
1. Implement TruthRepository
2. Add import-linter contract
3. Add runtime check that agent processes lack TRUTH_DATABASE_URL

## Expected Files / Modules
backend/yourguilty/truth/store.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Agent modules cannot import truth
- [ ] App role cannot read truth

## Testing Requirements
INV-03 tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
