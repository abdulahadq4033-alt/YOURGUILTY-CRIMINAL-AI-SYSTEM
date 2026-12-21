# TASK-AUD-007: Probe model provider capabilities

Status: COMPLETED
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
- [x] Each capability is yes/no/partial with evidence (live-probed Groq `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`; xAI & local remain `unknown`/`UNVERIFIED`)
- [x] Keys read from environment only
- [x] Failures recorded not hidden

## Testing Requirements
Probe runs against a mock server in tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
Live-probed Groq API capabilities using owner-supplied key (ephemeral env var only, zero secrets persisted) and recorded verified results for `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, and `openai/gpt-oss-20b` in `config/models.yaml` and `docs/audit/PROVIDER_PROBE.md`. Also fixed `scripts/probe_providers.py` with `User-Agent` header and a 32×32 PNG vision probe (required by `qwen/qwen3.8-27b`).

- **Files changed:** `scripts/probe_providers.py`, `config/models.yaml`, `docs/audit/PROVIDER_PROBE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.
- **Verification:**
  - Live Groq probes: `openai/gpt-oss-120b` (`json_mode/native_schema/tools: yes`, `vision: no`), `qwen/qwen3.8-27b` (`json_mode/native_schema/tools/vision: yes`), `openai/gpt-oss-20b` (`json_mode/native_schema/tools: yes`, `vision: no`); rate limits `100 req / 8000 TPM`.
  - Mock-server test suite: `pytest tests/test_probe_providers.py` → `3 passed`; `ruff check . ../scripts/probe_providers.py` → passed.
- **Deviations:** xAI and local `llama.cpp` remain `unknown`/`UNVERIFIED` (credentials/URL not supplied).
- **Open issues:** Owner advised to rotate the Groq API key shared in chat. `context_window` and `price_per_mtok` remain `null` (`UNVERIFIED`).
