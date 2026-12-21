# Model Provider Capability Probe (`TASK-AUD-007`)

Last live probe: **`2026-12-21`** via [`scripts/probe_providers.py`](../../scripts/probe_providers.py) (zero API keys stored or logged).

## Measured Status (`2026-12-21`)

| Profile | Provider | Model | `json_mode` | `native_schema` | `tools` | `vision` | Rate Limits (Headers) | Status |
|---|---|---|---|---|---|---|---|---|
| `groq-reasoning` | `groq` | `openai/gpt-oss-120b` | `yes` (738 ms) | `yes` (520 ms) | `yes` (308 ms) | `no` (HTTP 400: content must be string) | 100 req / 8000 TPM | **VERIFIED** |
| `groq-multimodal` | `groq` | `qwen/qwen3.8-27b` | `yes` (281 ms) | `yes` (450 ms) | `yes` (291 ms) | `yes` (474 ms, >=32px PNG) | 100 req / 8000 TPM | **VERIFIED** |
| `groq-fast` | `groq` | `openai/gpt-oss-20b` | `yes` (552 ms) | `yes` (524 ms) | `yes` (171 ms) | `no` (HTTP 400: content must be string) | 100 req / 8000 TPM | **VERIFIED** |
| `xai-main` | `xai` | `null` | `unknown` | `unknown` | `unknown` | `unknown` | `null` | `UNVERIFIED` (`XAI_API_KEY` absent) |
| `local-llama` | `local` | `null` | `unknown` | `unknown` | `unknown` | `unknown` | `null` | `UNVERIFIED` (`LOCAL_LLM_BASE_URL` absent) |

## Provider Quirks Observed
- **Groq HTTP `User-Agent`:** Sending a `User-Agent` header prevents Cloudflare 403 rejections from bare `urllib` requests (`scripts/probe_providers.py` now sets `User-Agent: yourguilty-probe/1.0`).
- **Groq Vision Minimum Size:** `qwen/qwen3.8-27b` rejects 1×1 PNG probes (`"Image must have at least 32 pixels in each dimension"`); upgrading the probe fixture to 32×32 PNG passed (`HTTP 200`, `474 ms`).
- **Available Groq model IDs returned on `2026-12-21`:** `allam-2-7b`, `canopylabs/orpheus-arabic-saudi`, `canopylabs/orpheus-v1-english`, `meta-llama/llama-prompt-guard-2-22m`, `meta-llama/llama-prompt-guard-2-86m`, `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.8-27b`, `whisper-large-v3`, `whisper-large-v3-turbo`.
- **Note on Rate Limit Headers:** `x-ratelimit-limit-requests: 100` corresponds to the observed reset window (`43m`–`1h55m`); `x-ratelimit-limit-tokens: 8000` is the per-minute token budget.

## Mock-Server Verification
`backend/tests/test_probe_providers.py` verifies full-capability, partial/failure recording, secret redaction (`***REDACTED***`), and missing-key skipping against a local `ThreadingHTTPServer`.

## Re-Running Live Probes (xAI / Local)
Supply keys via environment variables only (never commit keys):

```powershell
$env:XAI_API_KEY = "<your-key>"
$env:XAI_MODEL = "<model-id>"
# Optional local llama-server:
# $env:LOCAL_LLM_BASE_URL = "http://127.0.0.1:8080/v1"
# $env:LOCAL_LLM_MODEL = "<model-id>"
uv --directory backend run --no-sync python ../scripts/probe_providers.py --output ../var/probe_results.json
```
