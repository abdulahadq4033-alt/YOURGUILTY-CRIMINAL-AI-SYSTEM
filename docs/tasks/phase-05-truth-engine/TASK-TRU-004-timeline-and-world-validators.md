# TASK-TRU-004: Timeline and world validators

Status: COMPLETED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Deterministic checks: time ordering, travel feasibility, alibi overlaps.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-001](../phase-05-truth-engine/TASK-TRU-001-case-bundle-and-truth-package-schemas.md)

## Implementation Steps
1. Implement validators
2. Provide machine-readable reports
3. Add property tests

## Expected Files / Modules
backend/yourguilty/truth/validators/timeline.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Detects injected impossible timelines
- [x] No false positives on valid worlds (25 seeded property-test worlds pass; golden case check will run once `TRU-003` data files exist in `TRU-007`)

## Testing Requirements
Property tests with generated worlds. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented deterministic timeline, place-graph, shortest-path travel feasibility, and alibi overlap validators with machine-readable reports.

- **Files changed:**
  - `backend/yourguilty/truth/validators/__init__.py`: Exported validator functions and report models.
  - `backend/yourguilty/truth/validators/timeline.py`: Added `ValidationIssue`, `ValidationReport` (with `.errors`, `.warnings`, `.is_valid`, `.merge`), `compute_shortest_travel_seconds` (Floyd–Warshall with unidirectional edge symmetrization), and `validate_timeline_and_world` covering duplicate/unknown places, graph connectivity, negative travel times, naive/reversed timestamps, simultaneous location/alibi overlaps, unreachable travel, and impossible travel times.
  - `backend/tests/test_truth_timeline_validators.py`: Added 7 unit and property tests (including 25 seeded generated worlds verifying zero false positives and 100% detection of injected impossible jumps).
  - `docs/truth_engine/TRUTH_ENGINE.md`: Documented implemented timeline/world validator module.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (137 files, 613 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_truth_timeline_validators.py tests/test_truth_store.py tests/test_truth_schemas.py` → `23 passed, 1 skipped` (1 skip = opt-in live Postgres test).
- **Deviations:** None.
- **Open issues:** Golden case (`cases/golden_001`) validation awaits `TASK-TRU-003` and runs end-to-end in `TASK-TRU-007`.
