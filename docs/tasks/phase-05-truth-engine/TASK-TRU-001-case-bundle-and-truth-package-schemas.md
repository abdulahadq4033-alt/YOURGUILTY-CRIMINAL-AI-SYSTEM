# TASK-TRU-001: Case Bundle and Truth Package schemas

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Pydantic schemas for bundle, truth package, beliefs, evidence origins, planted contradictions, manifest.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Implement models per truth_engine docs
2. JSON schema export
3. Version fields

## Expected Files / Modules
backend/yourguilty/truth/schemas.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Hidden-only fields exist only in truth models
- [ ] Bundle models cannot represent truth fields

## Testing Requirements
Schema tests incl. attempt to serialize truth into bundle fails. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
