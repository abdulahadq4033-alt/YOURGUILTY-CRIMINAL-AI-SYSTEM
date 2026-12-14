# TASK-DB-008: PermissionService core

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: LARGE

## Objective
Implement allowed_evidence_ids, can_read_*, record cursor and label propagation per governance/AGENT_PERMISSIONS.md.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-004](../phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md), [TASK-DB-005](../phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md)

## Implementation Steps
1. Implement role default rules and grant/disclosure/admission resolution
2. Implement label intersection helper
3. Cache only per principal+state_version

## Expected Files / Modules
backend/yourguilty/permissions/service.py, labels.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Matches default access table for every role
- [x] Derived labels never exceed source scopes
- [x] Uniform not_available behavior

## Testing Requirements
Unit + property tests (permission monotonicity: more grants never reduce access; derived ⊆ sources). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented the deterministic `PermissionService` in `backend/yourguilty/permissions/service.py` and label helpers in `backend/yourguilty/permissions/labels.py`.

Behavior:
- `allowed_evidence_ids`: role defaults plus active grants, disclosures, and this trial's admissibility decisions, always joined to the trial's `case_id` so cross-case grants never leak. Prosecutor/defense/jurors add admitted evidence; the judge adds all submitted/under-review/admitted/excluded items; witnesses/suspects add evidence they own; the detective's assignment is the authoritative `evidence_grants` ACL; spectator has no evidence retrieval (public stream only); `system` is the trusted backend principal and sees all case evidence.
- `can_read_evidence`, `can_read_chunk` (parent evidence + inherited chunk label re-check), `can_read_event` (public / record / private + principal scope), and `visible_record_cursor` (highest visible public/record sequence; private notes never advance the official record cursor).
- Caches are keyed by principal id + trial id + `state_version` + purpose; no cross-principal cache (INV-08). Revocations and new grants become visible only after a state version bump.
- Unknown principals, trials, chunks, and events fail closed with empty/false/0 results, giving no existence hints (uniform not_available behavior).

Tests: `backend/tests/test_permissions_service.py` (role defaults, cross-case isolation, fail-closed behavior, chunk/label authorization, channel/scope event rules, cursor semantics, state-version cache, monotonicity) and `backend/tests/test_permissions_labels.py` (exhaustive finite-domain INV-05 property over all 1–3 label combinations, commutativity/idempotence, role/scope matrix). 15 passed; full backend suite 94 passed, 4 skipped; ruff clean.

Deviations / interpretations: (1) "assigned investigation material" is represented by active `evidence_grants`, consistent with DB-004's authoritative ACL and the Truth Engine distributor; (2) record-channel events are readable by record-facing roles (judge, prosecutor, defense, juror), while witnesses/suspects read them only when explicitly in `principal_scope`; private events always require explicit scope; (3) `purpose` is accepted and included in the cache key but does not change MVP resolution because no purpose-specific rule is documented. Open issues: none requiring an ADR; the channel-presence interpretation should be confirmed when ORC-002 defines event publishing.
