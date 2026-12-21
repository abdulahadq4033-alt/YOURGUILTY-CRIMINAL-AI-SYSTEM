# Model Provider Capability Probe (`TASK-AUD-007`)

Status: **Probe tooling verified on local mock server; live provider endpoints `UNVERIFIED` (no API keys present in this shell).**

## Measured Status (`2026-12-21`)

| Profile | Provider | Env Key Present? | `json_mode` | `native_schema` | `tools` | `vision` | Status |
|---|---|---|---|---|---|---|---|
| `groq-main` | `groq` | No (`GROQ_API_KEY`) | `unknown` | `unknown` | `unknown` | `unknown` | `UNVERIFIED` |
| `xai-main` | `xai` | No (`XAI_API_KEY`) | `unknown` | `unknown` | `unknown` | `unknown` | `UNVERIFIED` |
| `local-llama` | `local` | No (`LOCAL_LLM_BASE_URL`) | `unknown` | `unknown` | `unknown` | `unknown` | `UNVERIFIED` |

## Mock-Server Verification
`backend/tests/test_probe_providers.py` verified `scripts/probe_providers.py` against a local `ThreadingHTTPServer`:
- Full-capability mock server → `yes` for all 4 capabilities + `x-ratelimit-remaining-requests` captured.
- Partial/failing mock server → `json_mode: yes`, `native_schema: no` (400 recorded), `vision: no` (400 recorded), `tools: partial` (200 without `tool_calls`), and echoed sentinel API key redacted to `***REDACTED***`.
- Missing env key → `configured: false`, all capabilities `unknown`, zero network calls.

## How to Run Live Probes (Owner)
Supply keys via environment variables only (never commit keys or pass them on the CLI):

```powershell
$env:GROQ_API_KEY = "<your-key>"
$env:GROQ_MODEL = "<model-id>"
$env:XAI_API_KEY = "<your-key>"
$env:XAI_MODEL = "<model-id>"
# Optional local llama-server:
# $env:LOCAL_LLM_BASE_URL = "http://127.0.0.1:8080/v1"
# $env:LOCAL_LLM_MODEL = "<model-id>"
uv --directory backend run --no-sync python ../scripts/probe_providers.py --output ../var/probe_results.json
```

Copy confirmed capabilities into `config/models.yaml`.
