# TASK-HAR-002: Provider interface, model registry and provider-leak lint

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
StructuredGenerator protocol and models.yaml loader; forbid provider code outside providers/.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md), [TASK-AUD-007](../phase-00-repository-audit/TASK-AUD-007-probe-model-provider-capabilities.md)

## Implementation Steps
1. Implement protocol and request/result models
2. Load capability registry
3. Lint/test: no provider SDK imports or provider-name branches outside providers/

## Expected Files / Modules
backend/yourguilty/providers/interface.py, registry.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Agent modules depend only on the protocol
- [x] Lint failure demonstrated

## Testing Requirements
Architecture test. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented `StructuredGenerator` protocol, normalized request/result/error models, `config/models.yaml` capability registry loader, and provider-leak architecture lint tests.

- **Files changed:**
  - `backend/yourguilty/providers/interface.py`: Added frozen `extra="forbid"` models (`Message`, `ImageRef`, `ToolSpec`, `SamplingParams`, `Budget`, `Usage`, `GenerationRequest`, `GenerationResult`), typed errors (`ProviderError`, `ProviderTimeoutError`, `ProviderRateLimitError`, `ProviderSchemaError`, `ProviderContentFilterError`, `ProviderUnavailableError`), and `@runtime_checkable StructuredGenerator` protocol.
  - `backend/yourguilty/providers/registry.py`: Added `ModelProfile`, `StructuredCapabilities`, `PricePerMTok`, `RateLimits`, `ModelRegistry`, `RegistryValidationError`, and `load_model_registry` (JSON + YAML via PyYAML or minimal stdlib fallback for `config/models.yaml`).
  - `backend/yourguilty/providers/__init__.py`: Re-exported interface and registry symbols.
  - `backend/tests/test_provider_architecture.py`: Verified runtime protocol check, loaded `config/models.yaml` (3 verified Groq profiles + 2 `UNVERIFIED`), tested validation errors, scanned `backend/yourguilty/` outside `providers/` for SDK imports and provider-name branches, and demonstrated lint failure on synthetic leaks.
  - `docs/providers/MODEL_PROVIDERS.md`: Documented implemented interface, registry loader, and architecture test.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (144 files, 657 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_provider_architecture.py` → `5 passed in 1.51s`.
- **Deviations:** Added a minimal stdlib YAML fallback inside `registry.py` because `PyYAML` is not installed in `.venv` (zero new dependencies added).
- **Open issues:** None. Unlocks `TASK-HAR-003` (OpenAI-compatible provider adapter).
