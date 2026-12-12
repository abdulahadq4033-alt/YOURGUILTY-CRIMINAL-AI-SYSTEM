# LangGraph Workflows

LangGraph is used for structured agent workflows and checkpointing, inside the deterministic Trial Orchestrator (ADR-003). Not used for free agent conversation, and no LLM supervisor node.

## Parent graph `trial_graph`
Nodes = phases (deterministic function nodes). Edges = conditional on state `phase`. State (`TrialState`, Pydantic/TypedDict) contains only:
`trial_id, phase, state_version, record_cursor, turn_no, active_turn_token, pending_objection_id, evidence_workflow_ids, jury_stage`. **No private text.**

```mermaid
flowchart TD
  S[start] --> PI[pretrial_investigation subgraph]
  PI --> SI[suspect_interview subgraph]
  SI --> OP[opening node]
  OP --> PC[prosecution_case]
  PC --> DC[defense_case]
  DC --> CL[closing node]
  CL --> JV[jury subgraph: independent votes]
  JV --> JD[jury subgraph: deliberation]
  JD --> JU[judicial_decision node]
  JU --> VR[verdict_report node]
```

## Subgraphs
| Subgraph | Flow | Notes |
|---|---|---|
| `investigation` | plan → retrieve → inspect → decide → report | Detective; budgets from policy; per-side private |
| `suspect_interview` | question → answer → record → (loop ≤N) | Statements recorded with `interview` provenance |
| `examination` | examiner proposes `question_witness` → **objection window** → (ruling) → witness `give_testimony` → boundary check → claim extraction → loop | One subgraph run per witness examination (direct, cross, redirect) |
| `evidence_submission` | submit → judge review (`rule_on_admissibility`) → executor grants/denies → disclosure events | Opposing objections allowed |
| `objection_review` | raise → respond → rule → apply | Called from examination and submission |
| `jury` | parallel independent votes (fan-out) → reveal → deliberation rounds → parallel final votes (fan-out) → aggregate | Fan-out nodes run isolated contexts |

## Handoffs
Handoffs are conditional edges computed from the **last validated event**, never from model output. Example: after `raise_objection` executed → route to `objection_review`; after `rule_on_objection` → route back to the interrupted node.

## Parallel execution
Only where independence is required (jurors; optional parallel detective passes). Each branch builds its own context; results are merged by the executor; ordering of events is by commit order with a deterministic tie-break (juror id).

## Checkpointing and recovery
Postgres checkpointer (`UNVERIFIED` exact package/class — resolve in TASK-ORC-010). Checkpoint after each node. Recovery procedure: load checkpoint → compare `state_version` to event log head → if log ahead, rebuild state by folding events → continue. Idempotency key = `(trial_id, turn_no, action_hash)`.

## Pseudocode (examination loop)
```python
def examination(state):
    q = run_turn(examiner)                       # proposal
    ev = validate_and_execute(q)                 # question event or rejection
    if ev.rejected: return retry_or_pass(state)
    if objection_window.open(state):             # opposing counsel may act once
        obj = run_turn(opposing, allowed=[raise_objection, pass])
        if obj.is_objection:
            return Command(goto="objection_review")
    a = run_turn(witness)                        # give_testimony
    boundary_check(a)                            # extract claims, compare to knowledge
    execute(a); ledger.add(extract_claims(a))
    return Command(goto="examination" if more_questions(state) else "end")
```
