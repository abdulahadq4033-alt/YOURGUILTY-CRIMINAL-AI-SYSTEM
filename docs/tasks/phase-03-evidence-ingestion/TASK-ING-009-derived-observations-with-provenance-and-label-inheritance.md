# TASK-ING-009: Derived observations with provenance and label inheritance

Status: COMPLETED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
All derived records link to inputs and inherit labels.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-ING-006](../phase-03-evidence-ingestion/TASK-ING-006-normalization-and-structure-aware-chunking.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. Implement Observation/Provenance persistence
2. Apply label inheritance via PermissionService helper
3. Support supersedes_id on reprocessing

## Expected Files / Modules
backend/yourguilty/case_intelligence/provenance/observations.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Derived label ⊆ source labels
- [x] Provenance chain traversable

## Testing Requirements
Property test on label propagation. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented derived observation persistence, label inheritance, provenance construction, and metadata-only provenance traversal in `backend/yourguilty/case_intelligence/provenance/observations.py`, with raw ORM persistence and lookups in the repository layer (`backend/yourguilty/store/repositories/observations.py`) to keep the DB-009 boundary intact. Added 16 tests in `backend/tests/test_provenance_observations.py`.

What was implemented:
- **Domain model**: added frozen `Observation` (`observation_id`, `evidence_version_id`, `kind: Literal["ocr","caption","transcript","scene","entity"]`, `text`, `locator`, `provenance`, `label`, optional `confidence`, required `extracted_ts`, optional `supersedes_id`) and exported it from `yourguilty.domain`. Read-only `content`, `extractor`, and `extractor_version` properties expose the DB-003 content column mapping and provenance tool fields.
- **Label inheritance (INV-05)**: `inherit_observation_label` validates non-empty source labels, delegates composition to `PermissionService.label_for`, and independently verifies `is_at_least_as_restrictive` against every source (failing closed if a helper result would widen visibility). `create_observation`/`persist_observation` accept `source_labels` and have no `label` parameter, so callers cannot supply visibility.
- **Provenance builder**: `build_observation_provenance` validates producer/tool/model/locator/created_at, always prepends and deduplicates the source evidence version id in `inputs`, and records the source evidence version. A supplied `Provenance` must match the observation's `evidence_version_id` and is normalized to include the source version.
- **Persistence and supersession**: `ObservationRepository` inserts/loads rows and validates an existing evidence version, unique observation id, and optional `supersedes_id` referencing an existing observation on the same evidence version; self-supersession and cross-version supersession are rejected. Persistence flushes without committing and stores inherited labels/provenance as JSON. `load_observation` fails closed with `ObservationError` on malformed stored rows.
- **Metadata-only provenance trace**: `trace_observation_provenance` returns `ProvenanceTrace` with `ProvenanceNode`/`ProvenanceEdge` records, `unresolved_inputs`, and `truncated`. It traverses provenance inputs, the source evidence version, observation `supersedes`/`superseded_by` links, chunks (through `documents` to their evidence version), documents, evidence, and evidence versions. Node metadata includes original file `sha256`/`file_uri` plus extractor/locator/confidence metadata, but never observation content or chunk text. Missing artifacts become `unresolved` nodes, cycles are visited once, traversal is bounded by `max_depth`/`max_nodes` (marking `truncated=True` when limits cut exploration), and a missing root returns `None`.
- **Property test**: `test_label_propagation_property_derived_never_wider_than_sources` exhaustively checks all source-label combinations (sizes 1-3) over a finite universe of public/record/principal labels, asserting `is_at_least_as_restrictive(derived, source)` for every source and that `derived_from` is the union of source origins. Additional tests cover a widening PermissionService, invalid/empty labels, provenance normalization, persistence round-trip, same-version supersession, missing/duplicate/self-supersession failures, metadata-only traversal (no `content`/`text`), supersession traversal, unresolved inputs, cycles, depth/node caps, bounds validation, and malformed stored rows.

Files changed:
- Added `backend/yourguilty/store/repositories/observations.py`, `backend/yourguilty/case_intelligence/provenance/observations.py`, `backend/tests/test_provenance_observations.py`
- Updated `backend/yourguilty/domain/models.py`, `backend/yourguilty/domain/__init__.py`, `backend/yourguilty/store/repositories/__init__.py`, `backend/yourguilty/case_intelligence/provenance/__init__.py`
- Updated `docs/rag/EVIDENCE_PROVENANCE.md`, `docs/rag/EVIDENCE_INGESTION.md`, `docs/rag/MULTIMODAL_PROCESSING.md`
- Updated `docs/ARCHITECTURAL_DECISIONS.md` (Open issues log entry for observation supersession/trace authorization/media-reference columns)
- Updated `docs/tasks/phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md` and `docs/tasks/MASTER_TASK_TRACKER.md`

Tests run:
- `.\.venv\Scripts\python.exe -m pytest tests\test_provenance_observations.py -q` -> 16 passed
- `.\.venv\Scripts\python.exe -m pytest -q` -> 277 passed, 4 skipped, 1 warning
- `.\.venv\Scripts\ruff.exe check .` -> All checks passed!
- `.\.venv\Scripts\lint-imports.exe` -> Contracts: 6 kept, 0 broken.

Acceptance criteria:
- [x] Derived label ⊆ source labels: least-permissive composition via `PermissionService.label_for` plus independent source-by-source re-check; property test covers all finite-domain combinations; no label parameter is accepted by persistence.
- [x] Provenance chain traversable: source version and declared inputs are linked; trace reaches chunks/documents/evidence/evidence versions and supersession links metadata-only; missing inputs, cycles, and depth/node bounds are handled.

Deviations / scope notes:
- No new migration/table: DB-003's `derived_observations` columns are reused. `Observation.text` maps to `content`, extractor identity maps to `provenance.tool`/`tool_version`, `evidence_id` is resolved through `evidence_version_id`, and `keyframe_ref` has no DB column (current locators cover page/line/time/`frame_ts`/bbox; explicit keyframe file references remain future scope).
- ORM writes/loads and provenance metadata queries live in `store/repositories/observations.py`; `case_intelligence/provenance/` stays outside the DB-009 raw-ORM allow-list and delegates to the repository.
- `PermissionService.label_for` is session-free, so `inherit_observation_label` uses a session-less `PermissionService` when none is supplied; supplying a service still delegates through it and the defense-in-depth check always runs.
- Provenance trace is metadata-only and intentionally excludes observation/chunk text; `max_depth` must be >= 0 and `max_nodes` >= 1.

Open issues / follow-ups:
- `derived_observations.kind` is a free-form `String` in DB-003 while domain `Observation.kind` is restricted to the five spec literals; future observation kinds must extend the `Literal` (no schema migration needed).
- `trace_observation_provenance` performs no `PermissionService` authorization because it is an internal metadata-only helper; if an API endpoint exposes it, it must authorize the principal and filter metadata before returning it.
- Indexing/retrieval tasks (RAG-005 and later) that consume observations should select current generations using `supersedes_id` and keep locator/keyframe references available for cross-modal retrieval (RAG-015); `load_observation` loads a specific row as stored.
- `evidence_id` and `keyframe_ref` have no dedicated columns in `derived_observations`; if cross-modal retrieval needs indexed keyframe references or direct evidence-id queries, open a DB task rather than overloading locator JSON.
