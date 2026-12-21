# TASK-TRU-003: Hand-authored golden case (data files)

Status: COMPLETED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Author a complete fictional case: 3 witnesses, 1 suspect, ~8 documents, 2 images, 3 planted contradictions, 1 misleading timestamp, belief-vs-truth examples.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-001](../phase-05-truth-engine/TASK-TRU-001-case-bundle-and-truth-package-schemas.md)

## Implementation Steps
1. Write truth, timeline, beliefs, evidence origins, contradictions
2. Render evidence documents/images from facts
3. Define initial distribution and labels

## Expected Files / Modules
cases/golden_001/{bundle,truth,labels}
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Files conform to schemas
- [x] Every evidence item has origin events
- [x] Planted contradictions documented in truth only

## Testing Requirements
Validated by TRU-004/005 once available. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Authored the complete hand-crafted fictional golden case `cases/golden_001/` (*The Missing Ledger Key at Verbena Archive*).

- **Files added:**
  - `cases/golden_001/truth/truth_package.json`: Valid `TruthPackage` with 5 connected places + travel matrix, 3 witnesses (`char_w1` Meera, `char_w2` Arjun, `char_w3` Priya), 1 suspect culprit (`char_s1` Rohan), 7 true events (`te_01..te_07`), 7 `BeliefRecord`s covering `accurate`/`mistaken`/`partial`/`fabricated`, 10 `EvidenceOrigin`s linked to origin events, and 3 planted contradictions (`pc_01` alibi vs keycard, `pc_02` +5m CCTV clock offset, `pc_03` mistaken wall-clock observation).
  - `cases/golden_001/bundle/case_bundle.json`: Valid `CaseBundle` with zero hidden-only fields, stripped `PublishedKnowledgeSheet`s, `initial_distribution` (`prin_pros`, `prin_def`, `prin_judge`), and SHA-256 `BundleManifest`.
  - `cases/golden_001/bundle/evidence/`: 8 markdown documents (`ev_01_fir.md`..`ev_08_stmt_rohan.md`) and 2 deterministic RGB PNG images (`ev_09_gate_cctv.png`, `ev_10_locker_photo.png`).
  - `cases/golden_001/labels/eval_labels.json`: Evaluation labels (`verdict_truth`, `planted_contradiction_ids`, `key_evidence_ids`, `misleading_timestamp_evidence_id` + `300s` offset, `expected_citations`, `knowledge_boundaries`).
  - `backend/tests/test_golden_case_files.py`: Schema, validator (`assert_truth_package_valid`), composition, origin-event linkage, raw hidden-field absence, PNG header, and SHA-256 manifest verification tests.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (139 files, 633 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_golden_case_files.py tests/test_truth_publish.py tests/test_truth_integrity_validators.py tests/test_truth_timeline_validators.py tests/test_truth_store.py tests/test_truth_schemas.py` → `33 passed, 1 skipped` (1 skip = opt-in live Postgres test).
- **Deviations:** Evidence images are deterministic minimal RGB PNG placeholders generated via stdlib `zlib`/`struct` (no heavy image libraries required).
- **Open issues:** End-to-end DB publication + canary test runs next in `TASK-TRU-007`.
