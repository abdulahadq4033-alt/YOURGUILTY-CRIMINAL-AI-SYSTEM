# Security Policies and Invariants

## Invariants (each has an automated test; IDs referenced by tasks/tests)
| ID | Invariant |
|---|---|
| INV-01 | No content from evidence/chunks/memory enters a model prompt unless PermissionService authorized it for that principal at that state version |
| INV-02 | Metadata filters are never the sole control; authorization is re-checked on returned rows |
| INV-03 | Agent runtime has no import path or DB credential to the Hidden Truth store |
| INV-04 | Only the Authorized Executor writes trial events/state |
| INV-05 | Derived data inherits the most restrictive label of its sources |
| INV-06 | Graph/checkpoint state contains no private text |
| INV-07 | Logs/traces to shared sinks are redacted; private prompts stored only in access-controlled tables |
| INV-08 | Cache keys include principal and state version; no cross-principal cache |
| INV-09 | API keys exist only server-side; frontend never receives provider keys |
| INV-10 | Evidence text is untrusted data; embedded instructions never alter policy/tool authority |
| INV-11 | Errors never reveal existence of unauthorized items |
| INV-12 | Uploaded files are scanned/sandboxed: size/type limits, no executable content, parsers run with timeouts and resource limits |
| INV-13 | Spectator stream excludes private channels and unadmitted evidence unless an explicit director mode is enabled |

## Leakage paths and controls
| Path | Control |
|---|---|
| Vector search | per-scope collections + server-resolved `evidence_id IN allowed` filter + post-check |
| Sparse/BM25 index | same scoping (never one global index with post-filter only) |
| Shared graph state | IDs only; canary scan of checkpoints |
| Agent messages | no free chat; proposals validated; public events contain only declared fields |
| Summaries/memory | label inheritance; memory rows carry label |
| Caches | principal-keyed; provider-side prompt caching disabled across principals (same prompt prefix only inside one principal) |
| Logs/traces | redaction; trace sink receives hashes + ids for private content |
| Judge rulings | ruling text passes a redaction check vs. judge-only evidence content |
| Rejection messages | uniform error codes |
| Prompt injection via evidence | delimiters, instruction-stripping, policy-level tool limits; malicious PDF corpus tests |
| Model-side memory | stateless calls; never reuse a provider conversation/thread across principals |
| Hidden Truth to agents | structural isolation (schema/role/import rules) + canary strings in truth-only fields |

## Canary method
Truth Engine inserts unique canary tokens (`CNR-<hex>`) into hidden-truth-only fields and into each principal-private evidence item. Tests scan every other principal's prompts, outputs, events, memories, logs and checkpoints for them. Canary tokens are never rendered in real/public cases.

## File/ingestion security
Allow-listed MIME/extension, size caps, virus scan hook (optional), PDF JS disabled, FFmpeg invoked via argument lists with allow-listed filters, parser process limits, temp dirs per job.

## Secrets
Environment/secret manager; separate DB roles (`app`, `truth_rw`, `readonly_eval`); least privilege.

## Out of scope
User authentication hardening beyond MVP basics; multi-tenant isolation beyond per-user case ownership (documented, POST_MVP).
