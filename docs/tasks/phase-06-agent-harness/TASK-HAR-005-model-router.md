# TASK-HAR-005: Model router

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Static benchmark routing and interactive fallback chains.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-003](../phase-06-agent-harness/TASK-HAR-003-openai-compatible-provider-adapter.md)

## Implementation Steps
1. Implement profile resolution by role/task
2. Fallback only when mode=interactive
3. Record fallbacks

## Expected Files / Modules
backend/yourguilty/providers/router.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Benchmark mode never falls back
- [x] Fallback events logged

## Testing Requirements
Router tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented `ModelRouter` with strict static benchmark mode and interactive fallback chains with audit logging.

- **Files changed:**
  - `backend/yourguilty/providers/router.py`: Added `ModelRouter`, `RoutingConfig`, `RoutingMode`, and `FallbackEvent`. Enforces `mode="benchmark"` (never falls back), `mode="interactive"` (ordered fallback on retryable/schema errors only; never falls back on `ProviderContentFilterError`), capability filtering (`native_schema`/`json_mode`/`tools`/`vision`), `local_only` egress filtering, and `FallbackEvent` logging + optional sink callback.
  - `backend/yourguilty/providers/__init__.py`: Re-exported router symbols.
  - `backend/tests/test_provider_router.py`: 4 tests verifying benchmark purity, interactive fallback event logging, non-retryable filter error propagation, and vision/`local_only` filtering.
  - `docs/providers/MODEL_PROVIDERS.md`: Documented implemented router.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (147 files, 682 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_provider_router.py tests/test_harness_structured.py tests/test_provider_openai_compat.py tests/test_provider_architecture.py tests/test_harness_policy.py` → `25 passed in 3.66s`.
- **Deviations:** None.
- **Open issues:** None.
