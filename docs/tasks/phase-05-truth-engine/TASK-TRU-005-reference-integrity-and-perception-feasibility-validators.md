# TASK-TRU-005: Reference integrity and perception-feasibility validators

Status: COMPLETED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
IDs resolve; beliefs only about perceivable/told events; evidence origins linked.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-004](../phase-05-truth-engine/TASK-TRU-004-timeline-and-world-validators.md)

## Implementation Steps
1. Implement checks
2. Aggregate validation report
3. Fail publication on any error

## Expected Files / Modules
backend/yourguilty/truth/validators/integrity.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Injected dangling ID or impossible belief detected

## Testing Requirements
Mutation tests on golden case. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented deterministic reference-integrity, evidence-origin linkage, and perception-feasibility validators, plus an aggregated validation report and publication gate.

- **Files changed:**
  - `backend/yourguilty/truth/validators/integrity.py`: Added `TruthValidationError`, `validate_reference_integrity_and_perception` (unique IDs, culprit/actor/witness/holder/event/presence/contradiction ref resolution, non-empty `origin_event_ids`, `saw`/`heard` perception checks with `told_by`/`inferred`/`fabricated` exemptions, warning for unverified `claim` refs), `validate_truth_package` (merges timeline + integrity), and `assert_truth_package_valid`.
  - `backend/yourguilty/truth/validators/__init__.py`: Re-exported integrity validators and `TruthValidationError`.
  - `backend/tests/test_truth_integrity_validators.py`: Added 5 mutation/unit tests covering valid packages, impossible direct-perception beliefs, allowed `told_by`/`inferred`/`fabricated` beliefs, dangling refs, empty `origin_event_ids`, duplicate IDs, claim-ref warnings, presence-overlap perception, and `assert_truth_package_valid` gating.
  - `docs/truth_engine/TRUTH_ENGINE.md`: Documented implemented integrity and perception validators.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (138 files, 618 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_truth_integrity_validators.py tests/test_truth_timeline_validators.py tests/test_truth_store.py tests/test_truth_schemas.py` → `28 passed, 1 skipped` (1 skip = opt-in live Postgres test).
- **Deviations:** None.
- **Open issues:** Golden case (`cases/golden_001`) mutation check will run once `TASK-TRU-003` lands in `TASK-TRU-007`.
