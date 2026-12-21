# TASK-TRU-002: Truth store implementation and isolation tests

Status: IN_REVIEW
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
- [x] Agent modules cannot import truth (enforced by `import-linter` `truth-isolation` + AST test across `agents`, `harness`, `governance`, `case_intelligence`, `orchestration`)
- [x] App role cannot read truth (unit role guard rejects non-`truth_rw` Postgres engines; DB-007 schema/privilege isolation verified statically; **live Postgres test skipped** because `TRUTH_DATABASE_URL` / `DATABASE_URL` env vars are not set in this shell)

## Testing Requirements
INV-03 tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented `TruthRepository` over the isolated `truth` schema, lossless storage migration `0002_truth_world_metadata` (Option B approved by owner), runtime `assert_no_truth_env()` guard, and INV-03 isolation tests. Set to `IN_REVIEW` pending owner sign-off (security-boundary task per `AGY_WORKFLOW.md`).

- **Files changed:**
  - `backend/yourguilty/truth/store.py`: Added `TruthRepository`, `REQUIRED_TRUTH_ROLE` (`"truth_rw"`), `SealedTruthError`, `TruthNotFoundError`, `TruthPackageConflictError`. Supports transactional `save_truth_package`, `get_truth_package`, `get_truth_package_by_id`, `seal_truth_package`, `record_publication`, and `list_publications`. Refuses non-`truth_rw` Postgres engines, rejects duplicate IDs/cases, prevents re-sealing/overwriting sealed packages, hashes storage PKs for `evidence_origins` so multiple packages may share `evidence_id`, and normalizes naive SQLite timestamps to UTC on read.
  - `backend/yourguilty/truth/__init__.py`: Re-exported repository and exception symbols.
  - `backend/yourguilty/store/models/truth.py`: Added `TruthPackageRow.world_metadata` (JSON/JSONB) and `BeliefRecordRow.distortion_note` (nullable Text).
  - `backend/alembic/versions_truth/0002_truth_world_metadata.py`: Added Alembic migration adding `truth.truth_packages.world_metadata` (`JSONB DEFAULT '{}' NOT NULL`) and `truth.belief_records.distortion_note` (`TEXT NULL`).
  - `backend/yourguilty/core/config.py`: Added `assert_no_truth_env()` (case-insensitive check for `TRUTH_DATABASE_URL` without importing `yourguilty.truth` or leaking secret values).
  - `backend/tests/test_truth_store.py`: Added unit tests (lossless round-trip, seal/conflict guards, publication log, cross-package `evidence_id`, non-`truth_rw` rejection, `assert_no_truth_env`, AST check forbidding truth imports in runtime packages) and an opt-in live Postgres test (`RUN_POSTGRES_PRIVILEGE_TESTS=1`).
  - `docs/truth_engine/TRUTH_ENGINE.md`: Documented `TruthRepository`, `assert_no_truth_env`, and `0002_truth_world_metadata`.
  - `docs/ARCHITECTURAL_DECISIONS.md`: Logged open issue that `alembic -x scope=truth` sets `version_locations` too late inside `env.py`.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (135 files, 605 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_truth_store.py tests/test_truth_schemas.py tests/test_db_truth_isolation.py` → `19 passed, 5 skipped` (5 skips = opt-in `RUN_POSTGRES_PRIVILEGE_TESTS=1`).
  - Offline Alembic DDL generation with `version_locations='alembic/versions_truth'` and `scope=truth` → clean `0001_truth_tables` → `0002_truth_world_metadata` SQL (`ALTER TABLE truth.truth_packages ADD COLUMN world_metadata JSONB DEFAULT '{}' NOT NULL; ALTER TABLE truth.belief_records ADD COLUMN distortion_note TEXT;`).
- **Deviations:** Existing `import-linter` contracts `truth-isolation` and `truth-models-isolation` already protect `yourguilty.truth` (including `.store`) and `yourguilty.store.models.truth`; no duplicate contract added.
- **Open issues:**
  - Live Postgres migration `0002_truth_world_metadata` and `RUN_POSTGRES_PRIVILEGE_TESTS=1` tests not yet executed because `TRUTH_DATABASE_URL` / `DATABASE_URL` are not present in this environment.
  - `alembic -x scope=truth` CLI `version_locations` ordering bug logged in `docs/ARCHITECTURAL_DECISIONS.md`.
