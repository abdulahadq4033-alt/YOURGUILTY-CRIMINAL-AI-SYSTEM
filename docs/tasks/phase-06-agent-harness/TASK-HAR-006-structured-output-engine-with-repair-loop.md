# TASK-HAR-006: Structured output engine with repair loop

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Schema-constrained generation with validation and bounded repair.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-003](../phase-06-agent-harness/TASK-HAR-003-openai-compatible-provider-adapter.md)

## Implementation Steps
1. Choose mode per capability
2. Pydantic validation and ≤2 repairs
3. Typed errors

## Expected Files / Modules
backend/yourguilty/harness/structured.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Malformed outputs repaired or rejected within limits

## Testing Requirements
Tests with broken-output mock. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented `StructuredOutputEngine` with Pydantic validation, bounded repair loop (default `max_repairs=2`), and typed `StructuredOutputError`.

- **Files changed:**
  - `backend/yourguilty/harness/structured.py`: Added `DEFAULT_MAX_REPAIRS`, `StructuredOutputError`, `StructuredGenerationOutcome`, and `StructuredOutputEngine` depending strictly on `StructuredGenerator`. Handles `ProviderSchemaError` and Pydantic `ValidationError` by feeding exact field-level diagnostics back to the model within `max_repairs`, then failing cleanly with `StructuredOutputError`.
  - `backend/yourguilty/harness/__init__.py`: Re-exported structured output symbols.
  - `backend/tests/test_harness_structured.py`: 3 tests covering clean first-attempt validation, repairing schema + validation errors within budget, and raising `StructuredOutputError` after exhaustion.
  - `docs/agents/SHARED_AGENT_HARNESS.md`: Documented implemented `StructuredOutputEngine`.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (147 files, 682 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_provider_router.py tests/test_harness_structured.py tests/test_provider_openai_compat.py tests/test_provider_architecture.py tests/test_harness_policy.py` → `25 passed in 3.66s`.
- **Deviations:** None.
- **Open issues:** None. Unlocks Phase 05 `TRU-008`/`TRU-013`, Phase 04 `RAG-016`, Phase 06 `HAR-010`/`HAR-011`, Phase 07 `GOV-007`, and Phase 09 `AGT-006`.
