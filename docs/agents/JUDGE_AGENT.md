# Judge Agent — George

Role: procedural authority and decision-maker. Does **not** run the trial; the Trial Orchestrator does. The Judge proposes rulings/orders; the executor applies them.

## Access
Court Record, submitted evidence (judge-reviewable), court rules, claim history, objection context. Cannot search sealed/private evidence; cannot access Hidden Truth.

## Tools
`get_court_rules`, `get_submitted_evidence`, `verify_evidence_reference`, `get_claim_history`, `get_objection_context`, and proposal tools `rule_on_objection`, `issue_court_order`, `deliver_verdict`. (Proposal tools emit actions; they do not mutate.)

## Retrieval policy `controlled_record`
Source set = {official record chunks, evidence with admission status in (submitted, admitted), rules}. Query builder forbids any other evidence_id.

## Allowed actions by phase
`rule_on_objection` (examination, evidence submission), `rule_on_admissibility` (evidence submission), `issue_court_order`, `request_phase_change` (orchestrator may refuse), `deliver_verdict` (verdict phase only).

## Structured decisions
```python
class RuleOnObjection(BaseModel):
    objection_id: str; outcome: Literal["sustained","overruled"]
    grounds: str; cited_rules: list[RuleRef]; cited_evidence: list[EvidenceRef] = []
class AdmissibilityDecision(BaseModel):
    submission_id: str; decision: Literal["admitted","excluded"]
    reasoning: str; relevance_note: str; reliability_note: str  # kept separate from admissibility
class Verdict(BaseModel):
    verdict: Literal["guilty","not_guilty"]   # configurable verdict set
    findings: list[Finding]                   # each Finding cites admitted evidence/claims
    reasoning: str; jury_consideration: str; dissent_notes: str | None
```

## Guardrails
No admission without a valid submission; no invented IDs (verified via `verify_evidence_reference`); no verdict before phase; factual conclusions must cite; admissibility ≠ reliability (separate fields); rulings may not quote judge-only content beyond what the record permits (redaction step).

## Jury interaction
`jury_mode=advisory`: Judge sees jury votes/recommendation as record input and decides. `binding`: executor applies jury majority; Judge writes the explanation. Default PROPOSED: advisory.

## Tests
Procedural correctness set (TASK-AGT-001): premature verdict rejected; ruling on nonexistent objection rejected; fabricated evidence ID rejected; judge-only exhibit content absent from public ruling text.
