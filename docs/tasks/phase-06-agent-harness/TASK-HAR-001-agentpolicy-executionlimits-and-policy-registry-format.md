# TASK-HAR-001: AgentPolicy, ExecutionLimits and policy registry format

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: SMALL

## Objective
Schemas and loader for policies (YAML/JSON).

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Implement AgentPolicy models
2. Loader with validation
3. Initial placeholder policies

## Expected Files / Modules
backend/yourguilty/harness/policy.py, config/policies/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Invalid policy rejected with clear errors

## Testing Requirements
Schema tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented `AgentPolicy`, `ExecutionLimits`, `MemoryAccessPolicy`, `PolicyRegistry`, JSON/YAML loader, and initial placeholder policies for all 7 roles.

- **Files changed:**
  - `backend/yourguilty/harness/policy.py`: Added frozen `extra="forbid"` models (`AgentPolicy`, `ExecutionLimits`, `MemoryAccessPolicy` with `can_read_other_principals: Literal[False]`), `PolicyRegistry`, `PolicyValidationError`, `load_policy_file`, and `load_policy_directory` with human-readable error formatting (JSON via stdlib; YAML lazily via PyYAML when installed).
  - `backend/yourguilty/harness/__init__.py`: Re-exported policy symbols.
  - `config/policies/{judge,prosecutor,defense,detective,witness,suspect,juror}.json`: Initial validated placeholder role policies.
  - `backend/tests/test_harness_policy.py`: 8 unit tests verifying all 7 role policies load cleanly and invalid policies (unknown fields, invalid enums, non-positive limits, `can_read_other_principals: true`, malformed JSON, duplicate IDs, missing files, unsupported extensions) fail with clear errors.
  - `docs/agents/SHARED_AGENT_HARNESS.md`: Documented implemented policy schemas and registry location.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (142 files, 645 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_harness_policy.py` → `8 passed in 1.09s`.
- **Deviations:** Placeholder policies use JSON instead of YAML so zero new dependencies are required; loader also supports `.yaml`/`.yml` when PyYAML is installed.
- **Open issues:** None. Note: `TASK-HAR-002` depends on `TASK-AUD-007` (currently `NOT_STARTED`).
