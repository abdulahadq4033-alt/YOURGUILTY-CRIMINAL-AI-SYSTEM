# TASK-DB-013: Model call log and cassette storage tables

Status: COMPLETED
Priority: MEDIUM
Phase: 2
Scope: MVP
Estimated Complexity: SMALL

## Objective
Persist model calls for audit and replay.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-001](../phase-02-database/TASK-DB-001-sqlalchemy-base-sessions-and-alembic-migrations.md)

## Implementation Steps
1. model_calls table + cassette blob reference
2. Access restricted (admin/eval only)
3. Retention config

## Expected Files / Modules
backend/yourguilty/store/models/calls.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Call rows store hashes not raw private prompts by default
- [x] Raw stored only in restricted storage

## Testing Requirements
Model tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
Implemented the model-call audit and cassette reference tables in `backend/yourguilty/store/models/calls.py`, migration `backend/alembic/versions/0007_model_calls_and_cassettes.py`, retention settings in `backend/yourguilty/core/config.py`, and 8 tests in `backend/tests/test_db_model_calls.py`.

Design:
- `model_calls` matches `DATA_MODEL.md`: id, principal_id (nullable for system/truth generation), provider, model, prompt_hash, schema_name, latency_ms, tokens_in, tokens_out, cost_est, raw_ref, created_at. It has **no** raw prompt/response/content column; `prompt_hash` is validated and normalized to a 64-character SHA-256 digest. Metrics have non-negative check constraints and indexes cover principal+created, provider+model, and prompt hash.
- `model_cassettes` is the cassette blob reference: provider/model/request_hash unique, response_hash, content_sha256, storage_uri, media_type, size_bytes, retention_class (`ephemeral`/`standard`/`extended`), `contains_private_content` (default true), created_at, expires_at. Raw bytes live only in restricted storage; `storage_uri` rejects public `http(s)` URLs and must be a local/object path.
- `model_calls.raw_ref` references `model_cassettes.id` with `ON DELETE SET NULL`, so retention cleanup can delete raw replay content while keeping the audit row.
- Retention configuration: `MODEL_CALL_RETENTION_DAYS` (default 365), `CASSETTE_RETENTION_DAYS` (default 30), `CASSETTE_STORAGE_DIR` (default `./var/cassettes`), validated and documented as commented keys in `.env.example`.
- Access restriction is enforced by a source-scan test: `ModelCallRow`, `ModelCassetteRow`, and `store.models.calls` may only be imported by `store/models/`, `api/admin/`, `evaluation/`, and `harness/` (HAR-012 will add the recorder).

Verification: 8 passed (column contract, hash validation/normalization, persistence of hashes/metrics, cassette round-trip, restricted-URL/hash/retention rejection, cascade `SET NULL`, settings defaults/overrides/validation, access boundary). Full backend suite 126 passed, 4 skipped; ruff clean. Migration `0007_model_calls_and_cassettes` applied to the live Postgres database (0005 -> 0006 -> 0007) and `alembic check` reports no new upgrade operations.

Deviations: cassettes store metadata in Postgres and raw bytes outside it, per "raw stored only in restricted storage"; no database role separation for cassettes is added because the app process must write them during recording. Open issues: HAR-012 must enforce that the configured `CASSETTE_STORAGE_DIR` is actually permission-restricted at deployment time.
