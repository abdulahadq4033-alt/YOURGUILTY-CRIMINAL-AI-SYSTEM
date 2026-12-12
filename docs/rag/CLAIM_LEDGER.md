# Claim Ledger

Tracks every claim made on or about the record, linking support and contradiction.

## Claim schema
```python
class Claim(BaseModel):
    claim_id: str; case_id: str; trial_id: str | None
    speaker: PrincipalId; source_event_id: str | None; source_evidence_id: str | None
    text: str
    structured: StructuredClaim | None   # {subject, predicate, object, time, place, quantity}
    claim_type: Literal["event_time","location","identity","action","possession","statement_about","other"]
    status: Literal["asserted","supported","contradicted","contested","unproven","withdrawn"]
    label: AccessLabel
class ClaimEvidenceLink(BaseModel):
    claim_id: str; evidence_id: str; locator: Locator
    relation: Literal["supports","contradicts","context"]
    assessed_by: Literal["rule","llm","agent_asserted"]; confidence: float | None
```

## Creation
Claim extraction is **LLM-assisted** (Court Reporter service) from testimony/arguments/documents; extracted claims are validated: quote spans exist; structured fields parsed; entity IDs resolved against the case entity table. Failed extractions are flagged, not silently dropped.

## Contradiction detection
1. **Deterministic** on structured fields: same subject+predicate with different object; time/place conflicts using timeline arithmetic (including clock offsets); impossible co-presence; ID conflicts.
2. **LLM-assisted semantic** on unstructured text: proposes candidate contradictions with citations; results labeled `assessed_by=llm`, confidence recorded; never final. Disagreement between rule and LLM is surfaced, not resolved by majority.
3. Visibility: a contradiction link is visible only to principals who can see **both** sides' sources (label = intersection); the Defense is therefore never told about a contradiction that depends on private prosecution evidence.

## Status transitions
`asserted → supported/contradicted/contested/unproven` via ledger updates triggered by new evidence admission or testimony events; changes are events with provenance. Status is a *record-level* attribute: two principals may see different ledger views because of labels.

## Uses
Judge: `get_claim_history`; lawyers: `search_claim_support/contradictions`, `challenge_claim`; witness consistency checks; jury claim assessment; evaluation (planted contradiction recall).
