# TASK-TRU-006: Bundle publisher: grants, knowledge sheets, memory seeds

Status: COMPLETED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Publish only authorized information per principal.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-002](../phase-05-truth-engine/TASK-TRU-002-truth-store-implementation-and-isolation-tests.md), [TASK-DB-004](../phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md), [TASK-DB-011](../phase-02-database/TASK-DB-011-seed-fixtures-for-the-golden-case-skeleton.md)

## Implementation Steps
1. Write evidence rows and initial grants
2. Generate witness/suspect knowledge sheets without truth relations
3. Seed lawyer workspaces; write publication_log

## Expected Files / Modules
backend/yourguilty/truth/publish.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Sheets contain no relation_to_truth/motive fields
- [x] Principals can only read their initial grants (verified end-to-end with `PermissionService`)

## Testing Requirements
Canary tests on published artifacts. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented fail-closed Case Bundle publisher with canary leak guards, Knowledge Sheet projection stripping hidden truth fields, initial grant creation strictly from `initial_distribution`, and `truth.publication_log` audit recording. Set to `IN_REVIEW` pending owner sign-off (security-boundary task per `AGY_WORKFLOW.md`).

- **Files changed:**
  - `backend/yourguilty/truth/publish.py`: Added `HiddenTruthLeakError`, `PublishConflictError`, `PublishedBundleResult`, `verify_no_hidden_fields`, `build_knowledge_sheets` (strips `relation_to_truth`, `motive`, `distortion_note`, `about_event_ids`), and `publish_case_bundle` (validates `TruthPackage` gate before writes, scans bundle/sheets/seeds/log payload for hidden-only keys and `>= 16`-char truth canaries, upserts `CaseRow`, writes `CaseCharacterRow` validated via `PublicCharacterProfile`, writes `EvidenceRow` + idempotent `EvidenceGrantRow` rows strictly from `grants_by_principal`, appends ID/hash-only `PublicationLogEntry`).
  - `backend/yourguilty/truth/__init__.py`: Re-exported publisher symbols and sorted imports.
  - `backend/tests/test_truth_publish.py`: Added 3 comprehensive tests covering Knowledge Sheet field stripping and canaries, `PermissionService` read-grant enforcement and publication logging (plus idempotent re-publish), pre-write abort on invalid `TruthPackage`, canary leak detection in workspace seeds, unknown grant evidence rejection, and nested hidden-key detection.
  - `docs/truth_engine/TRUTH_ENGINE.md`: Documented implemented bundle publisher and leak guards.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (139 files, 633 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_truth_publish.py tests/test_truth_integrity_validators.py tests/test_truth_timeline_validators.py tests/test_truth_store.py tests/test_truth_schemas.py` → `31 passed, 1 skipped` (1 skip = opt-in live Postgres test).
- **Deviations:** Knowledge sheets and workspace seeds are returned in `PublishedBundleResult` because Phase 06 (`HAR-008`) owns persistent scoped memory storage.
- **Open issues:** None.
