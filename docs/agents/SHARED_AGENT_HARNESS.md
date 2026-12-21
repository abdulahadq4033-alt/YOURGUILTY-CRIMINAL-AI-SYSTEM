# Shared Agent Harness

One execution framework for all LLM agents. Package `harness/`. The harness never decides what is allowed — it asks the PermissionService and receives `allowed_actions` from the Trial Orchestrator.

## Components
| Component | Responsibility |
|---|---|
| RoleInstructions | Versioned prompt templates per policy (system prompt + role card) |
| ContextBuilder | Builds the **principal-scoped** prompt: record cursor events, own memory, retrieved evidence snippets (already authorized), turn instruction, allowed actions |

Implemented in `backend/yourguilty/harness/context.py` (`ContextBuilder`, `ContextBuildRequest`, `BuiltContext`, `AuthorizedSnippet`, `wrap_untrusted_text`, `UNTRUSTED_DATA_NOTICE`). Drops unauthorized evidence silently and escapes spoofed `</untrusted_` closing tags (INV-10).
| ScopedMemoryManager | Per-principal stores (workspace, notes, statements). Writes inherit labels; no cross-principal reads |

Implemented in `backend/yourguilty/harness/memory.py` (`ScopedMemoryManager`, `MemoryEntry`, `CrossPrincipalMemoryError`). Cross-principal reads return empty/`None` uniformly; summaries inherit `AccessLabel.restrict(...)` (INV-05).
| ToolRegistry | Tools with declared scopes; each tool call re-checks authorization server-side |

Implemented in `backend/yourguilty/harness/tools.py` (`ToolRegistry`, `RegisteredTool`, `ToolCallContext`, `ToolBudgetTracker`, `ToolResult`, `ToolAuthorizationError`, `ToolBudgetExceededError`). Enforces policy allow-list, role check, optional server authorizer, and per-tool/total turn budgets.
| ModelAdapter | `StructuredGenerator` over providers (providers/MODEL_PROVIDERS.md) |
| StructuredOutput | JSON-schema-constrained generation + Pydantic validation + bounded repair loop |

Implemented in `backend/yourguilty/harness/structured.py` (`StructuredOutputEngine`, `StructuredGenerationOutcome`, `StructuredOutputError`, `DEFAULT_MAX_REPAIRS = 2`). Depends strictly on `StructuredGenerator` and feeds exact Pydantic validation errors back during bounded repair attempts.
| Guardrails | Input wrapping of untrusted text, output scanning for ID formats not in the authorized set, banned-content checks; hidden-truth canary scan |

Implemented in `backend/yourguilty/harness/guardrails.py` (`OutputGuard`, `GuardrailViolation`, `GuardrailViolationError`, `extract_domain_ids`). Blocks unauthorized `ev_`/`evv_`/`doc_`/`chk_`/`clm_`/`evt_`/`obs_`/`sub_`/`rul_` IDs and canary leaks without echoing canary values.
| RetrievalIntegration | Calls `case_intelligence.retrieve(principal, query, intent)` — never a vector DB directly |
| ExecutionLimits | Token/call/time budgets per turn; retrieval round cap (default 3) |

Policy schemas and loader are implemented in `backend/yourguilty/harness/policy.py` (`AgentPolicy`, `ExecutionLimits`, `MemoryAccessPolicy`, `PolicyRegistry`, `load_policy_file`, `load_policy_directory`, `PolicyValidationError`). Initial placeholder JSON policies for all 7 core roles live in `config/policies/*.json`. `MemoryAccessPolicy.can_read_other_principals` is structurally locked to `False`.
| ErrorHandling | Typed errors (ProviderTimeout, SchemaFailure, RejectedAction); orchestrator decides retry/pass/escalate |

Implemented in `backend/yourguilty/harness/limits.py` (`TurnBudgetTracker`, `HarnessLimitExceededError`, `ErrorDisposition`, `map_error_to_signal`).
| Logging & Evaluation | `model_calls` rows, trace spans, prompt hashes, record/replay cassettes |

Implemented in `backend/yourguilty/harness/cassettes.py` (`CassetteGenerator`, `FileCassetteStore`, `CassetteMissError`, `compute_request_hash`, `redact_secrets`). Writes redacted JSON cassettes outside DB and hash/metadata-only `ModelCassetteRow`/`ModelCallRow` rows (DB-013).

## Turn execution (pseudocode)
```python
def run_turn(turn: TurnSpec) -> ProposedAction:
    principal = turn.principal
    ctx = context_builder.build(principal, turn)        # PermissionService inside
    for attempt in range(limits.max_attempts):
        raw = generator.generate(ctx.messages, schema=schema_for(turn.allowed_actions))
        action = parse_and_repair(raw, schema)           # Pydantic; limited repairs
        guard.check_output(principal, action)            # unknown IDs, canaries
        return ProposedAction(turn_id=turn.id, principal=principal, action=action)
    return ProposedAction.pass_(turn)                    # safe fallback
```
The proposal then goes to the ValidationOrchestrator; rejections return as structured errors with bounded retries (max 2), then `pass`.

## Tool scoping
Each tool declares: `required_permissions`, `reads` (evidence classes), `writes` (always "propose", never direct), `budget`. Examples: `search_evidence` (Prosecutor/Defense/Detective), `get_court_rules` (Judge), `get_claim_history`, `compare_statements`, `build_alternative_timeline` (Defense, derived output stored with label of inputs).

## Record/replay
Every model call is cassette-recorded (request hash → response). Replay mode returns recorded responses so a trial can be re-executed deterministically for debugging and fair benchmarking.

## What the harness must not do
Hold unrestricted graph state; cache across principals; log raw private prompts to shared sinks; import `truth/`; choose providers by itself outside the router.
