# TASK-AUD-007: Probe model provider capabilities

Status: IN_REVIEW
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Fill models.yaml with measured capabilities for Groq, xAI and the local llama.cpp server.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-002](../phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md)

## Implementation Steps
1. Create a probe script (structured output, tool calls, image input, context limit, latency)
2. Run probes with owner-supplied keys; never commit keys
3. Record results and rate limits; update providers/MODEL_PROVIDERS.md

## Expected Files / Modules
scripts/probe_providers.py, config/models.yaml, docs/audit/PROVIDER_PROBE.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Each capability is yes/no/partial with evidence (verified on mock server; live providers remain `unknown`/`UNVERIFIED` until owner supplies API keys)
- [x] Keys read from environment only
- [x] Failures recorded not hidden

## Testing Requirements
Probe runs against a mock server in tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
Built the provider capability probe script, baseline `config/models.yaml` capability registry (all live fields honestly marked `unknown` / `UNVERIFIED`), mock-server test suite, and owner probe instructions. Set to `IN_REVIEW`: no provider API keys (`GROQ_API_KEY`, `XAI_API_KEY`, `LOCAL_LLM_BASE_URL`) are present in this shell, so live probes await owner execution or owner approval to proceed into `TASK-HAR-002` with `unknown` defaults.

- **Files changed:**
  - `scripts/probe_providers.py`: Stdlib OpenAI-compatible probe covering `json_mode`, `native_schema`, `tools`, `vision`, latency, and rate-limit headers; reads keys from env only and redacts echoed secrets.
  - `config/models.yaml`: Baseline registry for `groq-main`, `xai-main`, and `local-llama` with `unknown`/`null` (`UNVERIFIED`) capabilities.
  - `backend/tests/test_probe_providers.py`: 3 local `ThreadingHTTPServer` mock tests (full capability, partial/400 failure recording + secret redaction, missing env key skip).
  - `docs/audit/PROVIDER_PROBE.md`: Measured status table and exact owner command to run live probes.
  - `docs/providers/MODEL_PROVIDERS.md`: Linked `scripts/probe_providers.py`, `config/models.yaml`, and `docs/audit/PROVIDER_PROBE.md`.
- **Verification:**
  - `uv --directory backend run --no-sync ruff check . ../scripts/probe_providers.py` → `All checks passed!`
  - `uv --directory backend run --no-sync pytest -q --tb=short tests/test_probe_providers.py` → `3 passed in 1.39s`.
- **Deviations:** Live Groq/xAI/local probes not run because keys are not set in this shell.
- **Open issues:** Run `scripts/probe_providers.py` with owner-supplied keys to populate `config/models.yaml` with confirmed live capabilities.
