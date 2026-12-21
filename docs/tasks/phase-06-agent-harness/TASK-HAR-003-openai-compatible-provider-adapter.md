# TASK-HAR-003: OpenAI-compatible provider adapter

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
One adapter configured for Groq, xAI and llama-server.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-002](../phase-06-agent-harness/TASK-HAR-002-provider-interface-model-registry-and-provider-leak-lint.md)

## Implementation Steps
1. Implement chat call with structured modes
2. Config-driven quirks
3. Normalize usage/latency/errors

## Expected Files / Modules
backend/yourguilty/providers/openai_compat.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Adapter passes against a mock server for each mode
- [x] Real-key smoke tests optional/manual

## Testing Requirements
Mock-server tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented config-driven `OpenAICompatProvider` adapter supporting `native_schema`, `json_mode`, and `prompted` modes, tool calls, multimodal images (when confirmed), `local_only` egress enforcement, usage/latency normalization, and typed error mapping with secret redaction.

- **Files changed:**
  - `backend/yourguilty/providers/openai_compat.py`: Added `ProviderQuirks` and `OpenAICompatProvider` using stdlib `urllib.request` (zero external SDK dependencies). Reads API key from `os.environ[profile.api_key_env]`, sets `User-Agent`, enforces `vision == "yes"` for image requests, enforces `local_only` egress blocking, parses JSON objects (including fenced blocks fallback), normalizes `tokens_in`/`tokens_out`/`latency_ms`, and maps 429/5xx/timeout/content-filter/schema failures cleanly with secret redaction.
  - `backend/yourguilty/providers/__init__.py`: Re-exported `OpenAICompatProvider` and `ProviderQuirks`.
  - `backend/tests/test_provider_openai_compat.py`: Local `ThreadingHTTPServer` mock tests covering all 3 structured modes, tool calls, vision guard, `local_only` guard, HTTP 429 (`Retry-After`), HTTP 503, content filter, bad JSON, timeout, and secret redaction.
  - `docs/providers/MODEL_PROVIDERS.md`: Documented implemented OpenAI-compatible adapter.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check .` → `All checks passed!`
  - `uv --directory backend run --no-sync lint-imports --no-cache` → `7 kept, 0 broken` (145 files, 667 dependencies).
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_provider_openai_compat.py tests/test_provider_architecture.py` → `10 passed in 3.98s`.
- **Deviations:** Named module `openai_compat.py` per task file (`Expected Files / Modules`).
- **Open issues:** None. Unlocks `TASK-HAR-004`, `TASK-HAR-005`, `TASK-HAR-006`, and `TASK-HAR-012`.
