# TASK-TRU-001: Case Bundle and Truth Package schemas

Status: COMPLETED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Pydantic schemas for bundle, truth package, beliefs, evidence origins, planted contradictions, manifest.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Implement models per truth_engine docs
2. JSON schema export
3. Version fields

## Expected Files / Modules
backend/yourguilty/truth/schemas.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Hidden-only fields exist only in truth models
- [x] Bundle models cannot represent truth fields

## Testing Requirements
Schema tests incl. attempt to serialize truth into bundle fails. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented strict, versioned Pydantic v2 schemas separating Hidden Truth from publishable Case Bundles (`INV-03`).

- **Files changed:**
  - `backend/yourguilty/truth/schemas.py`: Added `TRUTH_SCHEMA_VERSION` (`"1.0"`), `BUNDLE_SCHEMA_VERSION` (`"1.0"`), `JSON_SCHEMA_DIALECT` (Draft 2020-12), `HIDDEN_ONLY_FIELD_NAMES`, shared models (`TruthRef`, `Place`, `TravelEdge`), hidden truth models (`PresenceInterval`, `TruthCharacterProfile`, `TrueEvent`, `BeliefRecord`, `EvidenceOrigin`, `PlantedContradiction`, `TruthPackage`), publishable bundle models (`BundleManifest`, `BundlePublicCharacter`, `InitialDistribution`, `BundleEvidenceItem`, `KnowledgeSheetItem`, `PublishedKnowledgeSheet`, `CaseBundle`, `PublicationLogEntry`), and JSON Schema exporters (`export_bundle_json_schemas`, `export_truth_json_schemas`). All models use frozen `extra="forbid"`; timestamps enforce timezone awareness.
  - `backend/yourguilty/truth/__init__.py`: Re-exported schema types, constants, and exporters.
  - `backend/tests/test_truth_schemas.py`: Added 10 parametrized/unit test cases verifying round-trip serialization, Draft 2020-12 JSON Schema disjointness between `CaseBundle` and `HIDDEN_ONLY_FIELD_NAMES`, rejection of hidden-only fields on `CaseBundle`, and rejection of hidden fields on bundle child models.
  - `docs/truth_engine/TRUTH_ENGINE.md`: Documented implemented schema module, version constants, and `holder_character_id` naming.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (134 files, 592 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_truth_schemas.py tests/test_db_truth_isolation.py` → `13 passed, 4 skipped` (4 skips = opt-in `RUN_POSTGRES_PRIVILEGE_TESTS=1`).
- **Deviations:** `BeliefRecord` uses `holder_character_id` instead of `holder` for consistency with `CharacterId` fields across the codebase.
- **Open issues:** None.
