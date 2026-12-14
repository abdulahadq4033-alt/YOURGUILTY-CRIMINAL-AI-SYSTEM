# Model Provider Capability Audit

**Status:** PENDING — no provider capability should be treated as verified by this template.

## Intended provider roles

- Groq API: primary hosted inference provider, subject to model availability, account limits, and tested capabilities.
- Ollama: secondary/local provider for development and lightweight fallback.
- Keep provider selection behind a common adapter. Do not assume identical support across providers or models.

## Required capability matrix

Complete one row per exact model ID and provider/API version.

| Provider | Exact model ID | Structured output | Tool calling | Vision | Context limit | Streaming | Rate limits | Tested date | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Groq | | | | | | | | | |
| Ollama | | | | | | | | | |

## Test cases

1. Plain text completion and streaming.
2. Strict JSON/schema-constrained output; validate locally even if provider claims schema support.
3. Tool-call proposal with malformed arguments and unknown tool name.
4. Context-window boundary behavior.
5. Timeout, rate-limit, network failure, and retry behavior.
6. Model unavailable / provider outage behavior.
7. For local models, measure cold-start time, warm latency, memory/RAM use, and CPU/GPU utilization on the target machine.

## Safety and routing requirements

- Keep API keys server-side; never expose them to the browser or commit them.
- Record provider/model identity for every generated action.
- Normalize outputs, but retain provider-specific capability metadata.
- Enforce action schemas, permissions, and procedural rules in backend code; model output is an untrusted proposal.
- Do not silently downgrade a critical judge/procedural decision to a weaker local model. Enter an explicit degraded/paused state when the configured policy requires it.
- Set per-task timeouts, bounded retries, and observability for latency/errors.
