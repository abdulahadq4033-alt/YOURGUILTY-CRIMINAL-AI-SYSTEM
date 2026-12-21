# Model Provider Architecture

Providers: Groq API, xAI API, local llama.cpp. **Capabilities differ** and must never be assumed identical. Provider facts below are `UNVERIFIED` until TASK-AUD-007 probes the live APIs; model names change often, so they live in config, not code. Probe script: `scripts/probe_providers.py`, baseline registry: `config/models.yaml`, status log: `docs/audit/PROVIDER_PROBE.md`.

## Interface (agent code depends only on this)
```python
class GenerationRequest(BaseModel):
    messages: list[Message]; response_schema: JsonSchema | None
    images: list[ImageRef] = []; tools: list[ToolSpec] = []
    params: SamplingParams; budget: Budget; principal_id: str; call_tag: str
class GenerationResult(BaseModel):
    parsed: dict | None; text: str | None; usage: Usage; latency_ms: int
    provider: str; model: str; raw_ref: str; structured_mode: Literal["native_schema","json_mode","prompted"]
class StructuredGenerator(Protocol):
    def generate(self, req: GenerationRequest) -> GenerationResult: ...
```
Agent logic imports `StructuredGenerator` only. Provider-specific code lives in `providers/`; an `if provider ==` outside that package fails CI (TASK-HAR-002 lint rule).

Implemented in `backend/yourguilty/providers/interface.py` (`StructuredGenerator`, `GenerationRequest`, `GenerationResult`, typed errors) and `backend/yourguilty/providers/registry.py` (`ModelRegistry`, `ModelProfile`, `load_model_registry` loading `config/models.yaml` via PyYAML or zero-dependency YAML subset fallback). Enforced by `backend/tests/test_provider_architecture.py`.

## Modules (adjusted from the proposed file list)
`provider_interface.py` · `capability_registry.py` + `model_registry.py` (one YAML: `models.yaml`) · `openai_compat_provider.py` (parametrized by base_url/quirks; serves xAI, Groq and `llama-server`, since all three expose OpenAI-style chat endpoints — `UNVERIFIED` per-provider quirks) · `local_provider.py` (llama.cpp specifics: GBNF grammar from JSON schema, `--mmproj` vision) · `model_router.py`. Separate `grok_provider.py`/`groq_provider.py` classes are created only if a quirk cannot be expressed in config.

Implemented so far: `backend/yourguilty/providers/interface.py`, `backend/yourguilty/providers/registry.py`, and `backend/yourguilty/providers/openai_compat.py` (`OpenAICompatProvider`, `ProviderQuirks`, stdlib `urllib.request`, default `User-Agent` header for Groq Cloudflare compatibility, secret redaction, `local_only` guard, `native_schema`/`json_mode`/`prompted` selection).

## Capability registry entry
```yaml
- id: groq-main
  provider: groq
  model: "<fill from AUD-007>"
  context_window: null         # UNVERIFIED
  structured: {native_schema: unknown, json_mode: unknown}
  tools: unknown
  vision: unknown
  price_per_mtok: {in: null, out: null}
  rate_limits: {rpm: null, tpm: null}
```
Fields start `unknown` and are filled by the probe task, which tests actual behavior (schema adherence, tool calls, image input).

## Router
Inputs: agent task, required capabilities (structured/vision/tools), latency/cost class, environment mode. `mode=benchmark`: static assignment from a run config; **no dynamic fallback** (fallback attempts are recorded as failures). `mode=interactive`: ordered fallback chain on timeout/5xx/schema-failure.

Implemented in `backend/yourguilty/providers/router.py` (`ModelRouter`, `RoutingConfig`, `FallbackEvent`). Enforces capability filtering (vision/tools/`local_only`) and logs every interactive fallback event; `mode="benchmark"` never falls back.

## Structured-output strategy
1. Native schema if capability confirmed; 2. JSON mode + schema in prompt; 3. prompted JSON. Always validate with Pydantic; repair loop ≤2; per-turn schemas small (only allowed actions) to reduce provider incompatibility with complex unions. Local: grammar-constrained decoding via llama.cpp (`UNVERIFIED` exact flags).

## Model selection by task (initial recommendation, PROPOSED)
| Task | Preferred class | Why |
|---|---|---|
| Judge verdict/rulings, Truth Engine generation | strongest available hosted model | reasoning and consistency |
| Lawyers | strong hosted | adversarial reasoning |
| Witnesses/Suspect/Jurors | mid-size hosted or local 7–8B-class | high volume, constrained knowledge |
| Claim extraction, query rewriting | small fast model | cheap, structured |
| Vision captions | provider with confirmed vision; else local VLM | modality support |
Local inference will not match hosted quality or speed; treat as a degraded/offline tier and as a benchmark arm.

## Failure handling
Typed errors: Timeout, RateLimit (backoff with jitter), SchemaFailure, ContentFilter, Unavailable. Circuit breaker per provider. Costs/tokens recorded per `model_calls`.

## Benchmarks A–D
Configs `bench/configs/{all_grok,all_groq,all_local,mixed}.yaml` reference model profiles per role. Same case bundle, prompts, rules, seeds, and recorded evidence; repeated N runs; metrics from evaluation/AGENT_EVALUATION.md. Prompt formatting adaptations per model are versioned and listed in the run report.

## Security
Keys server-side; per-provider egress allow-list; prompt/response logging respects redaction; no private principal data sent to a provider that is disallowed by case config (`local_only` flag option for sensitive cases).
