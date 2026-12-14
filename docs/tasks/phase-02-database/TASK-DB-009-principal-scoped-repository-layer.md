# TASK-DB-009: Principal-scoped repository layer

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Data access functions for evidence/chunks/events that require a principal argument.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Wrap queries so principal is mandatory
2. Disallow raw evidence queries outside permissions/ and ingest/ modules (import rule)
3. Return not_available uniformly

## Expected Files / Modules
backend/yourguilty/store/repos/*.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] No repository method returns evidence without principal check
- [x] Lint rule or test enforces

## Testing Requirements
Tests with multiple principals. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented `PrincipalScopedRepository` in `backend/yourguilty/store/repositories/scoped.py`, read DTOs in `backend/yourguilty/store/repositories/views.py`, and exported both from `backend/yourguilty/store/repositories/__init__.py`.

Behavior:
- Every public read takes `principal` as its first argument: `get_evidence`, `list_evidence`, `get_chunk`, `list_chunks_for_evidence`, `get_event`, `list_events`.
- Reads delegate to `PermissionService` before content is returned and re-check authorization on fetched rows, so metadata filters are never the only guard.
- Denials and missing entities are uniform: single reads return `None`, collection reads return `[]`; no withheld counts, timing hints, or distinction between "missing" and "not allowed".
- Chunk reads verify the parent evidence grant, the inherited chunk label, and the evidence chain; event reads verify channel + principal scope; private events never appear for unauthorized principals.
- `list_events` orders by `seq`, supports `after_seq`/`limit`, and rejects negative values.

Boundary enforcement: `backend/tests/test_repository_scoped.py` scans every package module and fails if protected ORM symbols (`EvidenceRow`, `EvidenceVersionRow`, `DocumentRow`, `ExtractedChunkRow`, `DerivedObservationRow`, `TrialEventRow`) or raw `text()` SQL against their tables appear outside `store/models/`, `store/repositories/`, `permissions/`, and `case_intelligence/ingest/`. A separate test proves the scanner flags synthetic leaks and allows the legitimate layers.

Tests: 7 passed (`test_repository_scoped.py`: principal signature contract, multi-principal evidence/chunk/event reads, cross-case denial, uniform missing-vs-unauthorized behavior, boundary scan + scanner self-check). Full backend suite 101 passed, 4 skipped; ruff clean.

Deviations: none. The repository lives under the existing `store/repositories/` package rather than the suggested `store/repos/`. Open issues: none.
