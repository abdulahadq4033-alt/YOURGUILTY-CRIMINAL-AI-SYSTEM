# Agent Architecture

Seven specialist agent types share one harness (SHARED_AGENT_HARNESS.md). Differences live in **AgentPolicy configs**, prompts, tool sets, retrieval policies and small specialist workflows — not in seven code bases.

| Agent | Count | Objective | Retrieval scope | Private memory |
|---|---|---|---|---|
| Judge (George) | 1 | Procedure, rulings, verdict | Court Record + submitted evidence + rules | Ruling notes (record-safe) |
| Prosecutor | 1 | Prove theory | Own grants + disclosed + record | Workspace: theory, weak points, questions, pending submissions |
| Defense | 1 | Reasonable doubt | Own grants + disclosed + record | Workspace: prosecution claims, unproven claims, contradictions |
| Detective | 1 per side or shared (case config) | Investigate assigned material | Richest toolset, over **assigned** evidence only | Investigation reports (derived, cited) |
| Witness | N | Testify from own knowledge | Own knowledge sheet + own statements + disclosed info | Own statement history |
| Suspect | 1+ | Respond to accusations | Own knowledge sheet + assigned records + disclosed info | Own statements; privileged channel with Defense if rules allow |
| Jury A/B/C | 3 | Independent evaluation | Admitted evidence + transcript only | Own notes; initial vote sealed until all committed |

## Phase participation (who may act)
| Phase | Judge | Pros. | Def. | Det. | Wit. | Susp. | Jury |
|---|---|---|---|---|---|---|---|
| Pretrial investigation | – | – | – | ✔ | – | interviewed | – |
| Suspect interview | – | – | – | ✔ | – | ✔ | – |
| Opening | rules | ✔ | ✔ | – | – | – | – |
| Examination / cross | rules | ✔ | ✔ | – | ✔ | ✔ | – |
| Evidence submission | rules | ✔ | ✔ | – | – | – | – |
| Closing | rules | ✔ | ✔ | – | – | – | – |
| Jury independent vote | – | – | – | – | – | – | ✔ (parallel) |
| Deliberation | – | – | – | – | – | – | ✔ |
| Verdict | ✔ | – | – | – | – | – | – |

Authoritative matrix lives in `AgentPolicyRegistry` (governance/AGENT_PERMISSIONS.md).

## AgentPolicy schema (shared)
```python
class AgentPolicy(BaseModel):
    policy_id: str; role: Role
    prompt_template: str                 # versioned file id
    allowed_actions: dict[Phase, list[ActionType]]
    tools: list[ToolId]                  # registry ids, each with own scope checks
    retrieval_policy: RetrievalPolicyId  # see rag/RETRIEVAL_PIPELINE.md
    memory_scopes: list[MemoryScope]
    model_profile: ModelProfileId        # router key, static in benchmarks
    limits: ExecutionLimits              # max_tokens, max_tool_calls, max_retrievals, timeout_s
    output_schema_by_action: dict[ActionType, str]
```

## Communication
No direct agent-to-agent calls. Interaction is: proposed action → validation → event on a channel → other agents' next context built by their own ContextBuilder from events they are entitled to see.

## Shared rules
1. Every factual statement carries `evidence_refs` / `claim_refs`; unverifiable refs are rejected, never "fixed" by the model.
2. Agents may never output chain-of-thought into events; a `rationale` field (short, record-safe) is allowed.
3. Evidence text is untrusted data wrapped in delimiters; instructions inside evidence are ignored (GOV prompt-injection policy).
4. Deception is a **character attribute from the Case Bundle**, not a runtime choice.
