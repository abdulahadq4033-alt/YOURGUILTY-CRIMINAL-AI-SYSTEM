# Trial Orchestrator

Deterministic application controller (ADR-002). Package `orchestration/`. It is not an LLM and never judges argument quality.

## Responsibilities
| Area | Behavior |
|---|---|
| Phases | Finite state machine (below); transitions on rule conditions or validated `request_phase_change` |
| Turn scheduling | Issues a signed **turn token** `(trial_id, turn_no, principal, phase, allowed_actions, deadline)`; actions without a live token are rejected |
| Agent activation | Invokes harness for the active principal / runs a LangGraph subgraph |
| Context/permission routing | Supplies principal id + record cursor; the harness builds context via PermissionService |
| Evidence workflow | State machine: `uploaded → private → submitted → under_review → (admitted \| excluded) ` with disclosure events granting access |
| Events | Single writer of `trial_events` through the Authorized Executor; idempotency keys |
| Timeouts/recovery | Deadline per turn; on timeout/invalid output → `pass` action recorded; provider outage → retry policy, then pause trial |
| Checkpointing | LangGraph checkpoint per node; event log is truth; resume replays from last committed seq |

## Phase state machine
```mermaid
stateDiagram-v2
  [*] --> CASE_READY
  CASE_READY --> PRETRIAL_INVESTIGATION
  PRETRIAL_INVESTIGATION --> SUSPECT_INTERVIEW
  SUSPECT_INTERVIEW --> OPENING_STATEMENTS
  OPENING_STATEMENTS --> PROSECUTION_CASE
  PROSECUTION_CASE --> DEFENSE_CASE
  DEFENSE_CASE --> CLOSING_ARGUMENTS
  CLOSING_ARGUMENTS --> JURY_INDEPENDENT_VOTE
  JURY_INDEPENDENT_VOTE --> JURY_DELIBERATION
  JURY_DELIBERATION --> JUDICIAL_DECISION
  JUDICIAL_DECISION --> VERDICT_REPORT
  VERDICT_REPORT --> [*]
  PROSECUTION_CASE --> PAUSED
  DEFENSE_CASE --> PAUSED
  PAUSED --> PROSECUTION_CASE
```
Examination, cross-examination, evidence submission and objections are **sub-loops inside** PROSECUTION_CASE/DEFENSE_CASE (subgraphs).

## Turn token rule
`allowed_actions = policy.allowed_actions[phase] ∩ state-dependent set` (e.g., `rule_on_objection` only while an objection is pending; `respond_to_objection` only for the questioned side).

## Failure handling
| Failure | Action |
|---|---|
| Invalid/rejected action ×3 | record `pass`, continue |
| Model timeout | one retry, else `pass`; if provider unavailable, router fallback only if run is not a benchmark |
| Orchestrator crash | resume from checkpoint; event log idempotency prevents duplicates |
| Deadlock (no principal can act) | forced phase advance with logged reason |

## Invariants
1. Only the executor appends `trial_events`. 2. State version is monotonic; actions carry `expected_state_version`. 3. No phase skipping. 4. No agent action outside token.
