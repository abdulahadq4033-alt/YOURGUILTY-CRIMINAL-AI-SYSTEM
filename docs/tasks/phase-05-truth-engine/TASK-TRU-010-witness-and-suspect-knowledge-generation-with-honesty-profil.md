# TASK-TRU-010: Witness and suspect knowledge generation with honesty profiles

Status: COMPLETED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Generate knowledge sheets and suspect knowledge from beliefs; prior statements.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-009](../phase-05-truth-engine/TASK-TRU-009-character-profile-and-perception-filter-generator.md)

## Implementation Steps
1. Beliefs → sheets
2. Prior statements generated and checked ⊆ beliefs∪allowed fabrications
3. Honesty/lie targets

## Expected Files / Modules
backend/yourguilty/truth/generate/knowledge.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Statements consistent with sheet
- [x] Lies only on lie_targets

## Testing Requirements
Consistency tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented `HonestyProfile`, `PriorStatement`, `build_honesty_profiles`, `check_statement_consistency`, and `generate_knowledge_and_statements` ensuring prior statements trace strictly to owned beliefs and permitted `lie_targets`.

- **Files changed:** `backend/yourguilty/truth/generate/knowledge.py`, `backend/yourguilty/truth/generate/__init__.py`, `backend/tests/test_truth_generate.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** None.
- **Open issues:** None.
