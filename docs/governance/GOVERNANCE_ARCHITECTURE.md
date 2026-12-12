# Governance Architecture

Every proposed agent action passes centralized validation. The LLM proposes; backend validation decides; the **Authorized Executor** applies. The ValidationOrchestrator is **not** the Trial Orchestrator (scheduling vs. validation).

## Components
| Component | Type | Role |
|---|---|---|
| ActionSchemaValidator | deterministic | Pydantic discriminated-union validation, size/length limits, forbidden fields |
| AuthorizationEngine | deterministic | Principal may perform action type in current phase with valid turn token; references only entities the principal can see (via PermissionService) |
| ProceduralRuleEngine | deterministic | Trial rules: objection windows, one objection per question, examination order, evidence workflow state, disclosure rules, phase limits |
| EvidenceIntegrityValidator | deterministic | Every `evidence_ref`/`claim_ref` exists, belongs to an authorized set, locator valid, quoted text appears verbatim in the source (citation check) |
| SemanticEvaluator | probabilistic, **advisory** | Flags unsupported assertions, off-topic arguments, likely knowledge-boundary violations; can request revision, never commits |
| AgentPolicyRegistry | config | Role→phase→allowed actions, tools, limits, retrieval policy |
| ValidationOrchestrator | deterministic | Runs the pipeline, records `validation_records`, returns accept/reject with codes |
| Authorized Executor | deterministic | Only writer of trial state/events; applies validated action in a DB transaction, idempotent |

## Pipeline
```mermaid
flowchart LR
  A[ProposedAction] --> S[1 Schema]
  S --> Z[2 Authorization]
  Z --> P[3 Procedure]
  P --> E[4 Evidence integrity]
  E --> M[5 Semantic advisory]
  M --> X[Executor commit]
  S -. reject .-> R[Structured rejection]
  Z -. reject .-> R
  P -. reject .-> R
  E -. reject .-> R
  M -. revise .-> R
```
Stages 1–4 are blocking. Stage 5 is blocking only on configured hard categories (e.g., hidden-truth canary detected); otherwise it attaches warnings.

## Rejection contract
```python
class Rejection(BaseModel):
    code: Literal["SCHEMA","NOT_AUTHORIZED","WRONG_PHASE","PROCEDURE","BAD_REFERENCE","UNSUPPORTED_CLAIM","POLICY"]
    message: str            # safe, generic; never reveals existence of unauthorized items
    retryable: bool; hint: str | None
```
Rejection messages never distinguish "does not exist" from "not permitted".

## Executor guarantees
Single transaction: check `expected_state_version` → append events → update projections → bump version. Idempotency key prevents double-apply. No other module has write grants on `trial_events`.

## Diagram: who may write what
Agents → (propose only). Validation → (read-only on state). Executor → (write). Orchestrator → requests executor to apply system actions (phase transitions, turn tokens). Truth Engine → writes only to `truth` schema and the pre-trial bundle tables.
