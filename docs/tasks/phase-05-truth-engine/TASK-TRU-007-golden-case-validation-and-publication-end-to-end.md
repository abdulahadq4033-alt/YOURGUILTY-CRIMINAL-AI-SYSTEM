# TASK-TRU-007: Golden case validation and publication end to end

Status: COMPLETED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: SMALL

## Objective
Gate G2: validate and publish the golden case.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-003](../phase-05-truth-engine/TASK-TRU-003-hand-authored-golden-case-data-files.md), [TASK-TRU-005](../phase-05-truth-engine/TASK-TRU-005-reference-integrity-and-perception-feasibility-validators.md), [TASK-TRU-006](../phase-05-truth-engine/TASK-TRU-006-bundle-publisher-grants-knowledge-sheets-memory-seeds.md)

## Implementation Steps
1. Run validators
2. Publish into test DB
3. Run canary scan across published data

## Expected Files / Modules
backend/tests/truth/test_golden_case.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] All validators pass
- [x] Zero canary leaks
- [x] Truth unreachable from agent modules

## Testing Requirements
Test suite green. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Gate G2 passed end to end: `cases/golden_001` validates, persists/seals inside the isolated truth DB, publishes into the app DB with strict `PermissionService` grant isolation, passes full canary/hidden-field scans, and keeps `truth/` unreachable from runtime/agent modules. Also fixed a DB-009 raw-access boundary violation found during full-suite verification by delegating `EvidenceRow` and `EvidenceGrantRow` writes from `truth/publish.py` into `store/repositories/publish.py`.

- **Files changed:**
  - `backend/tests/truth/test_golden_case.py`: End-to-end Gate G2 test loading `cases/golden_001/{truth,bundle,labels}`, verifying `assert_truth_package_valid`, eval-label integrity, `TruthRepository` round-trip and seal immutability, `publish_case_bundle`, `PermissionService` isolation (`prin_pros` / `prin_def` / `prin_judge`), canary scan across every published DB row/artifact/log, `assert_no_truth_env`, and AST import isolation.
  - `backend/yourguilty/store/repositories/publish.py`: Added `ensure_evidence_item` and `ensure_active_grant` inside the authorized repository layer.
  - `backend/yourguilty/truth/publish.py`: Delegated evidence/grant writes to `store/repositories/publish.py` so `truth/publish.py` never imports `EvidenceRow` directly (keeps DB-009 scanner green).
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (140 files, 636 dependencies).
  - Full `pytest` suite (`583 passed, 5 skipped`, 2 failures caught: `test_repository_scoped.py` `EvidenceRow` in `truth/publish.py` and `belief_records` sort order in `test_golden_case.py`); both fixed and re-verified: `pytest tests/test_repository_scoped.py tests/truth/test_golden_case.py tests/test_truth_publish.py tests/test_golden_case_files.py` → `14 passed in 2.05s`.
- **Deviations:** None.
- **Open issues:** None. All currently unblocked Phase 05 MVP tasks (`TRU-001`–`TRU-007`) are now `COMPLETED`; `TRU-008`–`TRU-014` await Phase 06 (`HAR-006`). `TASK-RAG-019` is now unblocked.
