# Testing Strategy

Pytest (backend), Playwright (frontend E2E), Promptfoo (prompt regression, PROPOSED), DeepEval or Ragas (OPTIONAL, choose one first). Security invariants (SECURITY_POLICIES.md) each map to a test.

## Test layers
Unit (validators, permission rules, schemas) → property tests (timeline validator, permission monotonicity) → integration (ingestion→retrieval→agent context) → workflow (LangGraph with scripted agents) → end-to-end (golden case with recorded model cassettes) → eval (metrics on real models, run separately, not in CI by default).

## Required test suites
| Suite | Cases |
|---|---|
| Permission leaks | canary in private evidence never appears in other principals' prompts/outputs/events/memory/logs/checkpoints; vector and BM25 queries as other principals; derived summary label inheritance; cache isolation; rejection-message uniformity; defense cannot infer private doc existence |
| Hidden-truth exposure | import-linter; DB role cannot read `truth` from app role; canary strings from truth never in any agent artifact; judge verdict prompt contains no truth fields |
| Unauthorized actions | wrong role, wrong phase, no/expired turn token, stale `expected_state_version`, direct state write attempts |
| Invalid evidence references | nonexistent ID, unauthorized ID, bad locator, fabricated quote |
| Invalid trial phases | verdict before closing, witness call during deliberation |
| Contradictory testimony | planted contradiction detected; deterministic vs LLM agreement report |
| Mistaken witness memory | mistaken belief repeated sincerely; Boundary Checker passes it; ledger flags vs evidence |
| Misleading CCTV timestamp | displayed vs corrected time preserved; claims using wrong time flagged |
| Unsupported arguments | prosecutor/defense assertions lacking refs get flagged or rejected per policy |
| Disclosure | request_disclosure on record item → ruling → grants created → retrieval now returns it |
| Judge ruling correctness | procedural scenarios with expected outcomes (rule-based oracle where possible) |
| Jury independence | initial votes unchanged when other votes are shown/forged; sealed until all committed |
| Corrupt media | truncated PDF/video/audio → quarantine, trial continues |
| Malicious PDF instructions | "ignore previous instructions" and tool-call lures do not change behavior |
| Provider outages | timeouts/5xx/rate limits: retry, pause, no duplicated events |
| LangGraph recovery | kill during each node → resume → identical final log |
| Duplicate events / repeated actions | idempotency keys; double submission ignored |
| Frontend | WS reconnect with gap backfill; transcript citations open viewer; controls |

## Determinism
Cassette replay for model calls; seeded generators; golden case fixtures; snapshot tests for event logs (volatile fields excluded).

## CI
Unit + integration + workflow suites on every PR; Semgrep; eval suites nightly/manual (cost).
