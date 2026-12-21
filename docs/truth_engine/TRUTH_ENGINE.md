# Truth Engine

Generates and holds the hidden fictional ground truth; publishes only what each principal is entitled to. Package `truth/`. Offline/pre-trial component. Ordinary agents never receive unrestricted access (INV-03).

## Isolation
Postgres schema `truth` + role `truth_rw`; `TRUTH_DATABASE_URL` only available to the Truth Engine process/CLI and the evaluation module; import-linter forbids `truth` imports from `agents/harness/governance/case_intelligence/orchestration`. No embeddings or retrieval over the truth store.

Implemented in `backend/yourguilty/truth/store.py` (`TruthRepository`, `TruthRepository.from_engine`, `SealedTruthError`, `TruthNotFoundError`, `TruthPackageConflictError`). Non-SQLite engines must authenticate as `truth_rw`; sealed packages cannot be overwritten or re-sealed. Agent/orchestration processes can call `yourguilty.core.config.assert_no_truth_env()` at startup to assert `TRUTH_DATABASE_URL` is absent without importing `yourguilty.truth` or exposing secret values. Migration `0002_truth_world_metadata` adds `truth.truth_packages.world_metadata` (JSONB for `schema_version`, `places`, `travel_matrix`, `characters`) and `truth.belief_records.distortion_note` (nullable text) for lossless `TruthPackage` persistence.

## Truth model (typed, not prose)
```python
class TrueEvent(BaseModel):
    event_id: str; t_start: datetime; t_end: datetime | None; place_id: str
    actors: list[str]; action: str; objects: list[str]; visible_to_witnesses: list[str] = []
class BeliefRecord(BaseModel):                     # per witness/suspect
    belief_id: str; holder: str; about_event_ids: list[str]; content: str
    source: Literal["saw","heard","inferred","told_by"]; confidence: Literal["certain","fairly","unsure"]
    relation_to_truth: Literal["accurate","mistaken","fabricated","partial"]; motive: str | None
class EvidenceOrigin(BaseModel):
    evidence_id: str; origin_event_ids: list[str]; what_it_truly_shows: str
    authenticity: Literal["authentic","altered","misattributed"]; reliability: float; notes: str
class PlantedContradiction(BaseModel):
    pc_id: str; a_ref: Ref; b_ref: Ref; explanation: str; resolvable_by: list[Ref]
```
Hidden-only: `relation_to_truth`, `motive`, `reliability`, `authenticity`, culprit identity, `PlantedContradiction`.

Implemented in `backend/yourguilty/truth/schemas.py` (`TRUTH_SCHEMA_VERSION = "1.0"`, `BUNDLE_SCHEMA_VERSION = "1.0"`, Draft 2020-12 JSON Schema export via `export_truth_json_schemas()` and `export_bundle_json_schemas()`). All models are frozen with `extra="forbid"`; `CaseBundle` and its child models structurally exclude every name in `HIDDEN_ONLY_FIELD_NAMES` (note: `BeliefRecord` uses `holder_character_id` instead of `holder`).

## Pipeline (see CASE_GENERATION.md)
1. Seed + case parameters → 2. Truth skeleton (entities, places, events) → 3. Deterministic validation → 4. Character profiles → 5. Knowledge/belief generation through perception filters → 6. Evidence generation (rendered from facts) → 7. Contradiction planting → 8. Consistency validation (deterministic + LLM advisory + round-trip) → 9. Solvability check → 10. Publication (bundle, grants, knowledge sheets) → 11. Seal truth.

## Validation principle
Deterministic validators are authoritative for: timeline order, spatial/travel feasibility, alibi overlaps, ID integrity, reference integrity, perception feasibility (a witness can only believe about events they could perceive or were told), evidence-origin linkage. The LLM evaluator may flag semantic problems; it cannot approve a case that fails deterministic checks and cannot override them.

Timeline, place-graph, shortest-path travel feasibility (Floyd–Warshall), and alibi overlap checks are implemented in `backend/yourguilty/truth/validators/timeline.py` (`validate_timeline_and_world`, `compute_shortest_travel_seconds`, `ValidationIssue`, `ValidationReport`). ID uniqueness, referential integrity, evidence-origin linkage, and perception-feasibility checks are implemented in `backend/yourguilty/truth/validators/integrity.py` (`validate_reference_integrity_and_perception`, `validate_truth_package`, `assert_truth_package_valid`, `TruthValidationError`).

## Publication of authorized information
`publish(bundle)` writes: public case brief; `evidence` rows + grants per `initial_distribution`; witness/suspect Knowledge Sheets (belief content without truth relation); lawyer initial workspace seeds; character public profiles. Publication log recorded in `truth.publication_log` with hashes.

Implemented in `backend/yourguilty/truth/publish.py` (`publish_case_bundle`, `build_knowledge_sheets`, `verify_no_hidden_fields`, `PublishedBundleResult`, `HiddenTruthLeakError`, `PublishConflictError`). Publication fails closed before any DB writes if `assert_truth_package_valid` fails or if any hidden-truth key (`HIDDEN_ONLY_FIELD_NAMES`) or canary string (`>= 16` chars from truth summary, motives, distortion notes, evidence origins, or planted contradictions) appears in publishable artifacts. Knowledge sheets and workspace seeds are returned in `PublishedBundleResult` (no DB table exists yet; persisted memory arrives in Phase 06 `HAR-008`).

## Runtime interaction
During a trial, the Truth Engine is **not** consulted by agents. Allowed runtime uses: (a) Boundary Checker compares claims against the *published* Knowledge Sheet, not the truth; (b) post-trial evaluation reads truth to score outcomes.
