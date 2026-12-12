# TASK-FND-006: Docker Compose for Postgres and Qdrant

Status: NOT_STARTED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
Local services via Compose with separate DB roles prepared.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-002](../phase-01-foundation/TASK-FND-002-configuration-and-secrets-management.md)

## Implementation Steps
1. Write compose file (postgres, qdrant)
2. Init script creates roles app and truth_rw and schema truth
3. Document startup in README

## Expected Files / Modules
docker-compose.yml, infra/postgres/init.sql
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] `docker compose up` yields healthy services
- [ ] app role cannot access schema truth

## Testing Requirements
SQL privilege test in DB-007. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
