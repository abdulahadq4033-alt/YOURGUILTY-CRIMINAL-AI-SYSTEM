# TASK-DB-010: Canary leak-test harness

Status: COMPLETED
Priority: HIGH
Phase: 2
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Reusable tooling to plant canary tokens and scan artifacts.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Fixture generating cases with canaries in private evidence/truth fields
2. Scanner for strings in prompts, events, memories, logs, checkpoints
3. Pytest plugin/helpers

## Expected Files / Modules
backend/tests/support/canary.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Scanner detects an intentionally leaked canary
- [x] Gate G1 uses it

## Testing Requirements
Self-test with deliberate leak. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented the reusable canary harness in `backend/tests/support/canary.py` with 9 self-tests in `backend/tests/test_canary_harness.py`.

What was implemented:
- Token generation/scanning: canonical `CNR-<32 hex>` tokens, case-insensitive normalization, recursive scanning of strings, bytes, dicts, and lists (`scan_artifacts`), and `assert_no_canaries` with an explicit allowed set.
- `seed_canary_case`: builds on the DB-011 golden case, plants canaries in prosecution-private and defense-private chunks (with matching principal labels) and private events, and generates a truth-only canary that is deliberately never persisted to the app schema.
- `collect_visible_artifacts`: gathers exactly what a principal can see through `PrincipalScopedRepository` (evidence metadata, chunk text, event payloads) so scans happen at the same boundary the future ContextBuilder will use.
- Gate G1 (`run_gate_g1`): scans every role plus the spectator, fails on truth canaries or canaries outside the planted expected-reader set, and fails when an expected reader never receives its canary (catching silently broken fixtures). It accepts extra prompt/log/checkpoint artifacts for later harness and RAG tasks.
- Usage documented in `backend/tests/support/README.md`.

Verification: scanner detects a deliberately leaked token in a prompt, nested memory/checkpoint/log artifacts, and injected foreign canaries; the role visibility matrix (prosecutor, defense, detective, witness, judge, suspect, juror, spectator) matches the planted distribution; Gate G1 is green on the seeded case and red when a foreign canary is injected. 9 passed; full backend suite 118 passed, 4 skipped; ruff clean.

Deviations: the truth canary is generated but not written to the live `truth` schema at this layer, because the app test session has no truth-role access by design; TRU-007/TST-002 will plant it through the Truth Engine. Open issues: none.
