# Validation Pipeline

## Action schema design (Pydantic v2, discriminated union)
```python
class ActionEnvelope(BaseModel):
    action_id: str; trial_id: str; turn_token: str
    actor: PrincipalId; phase: Phase
    expected_state_version: int
    action: Annotated[Union[PresentArgument, QuestionWitness, GiveTestimony, SubmitEvidence,
        RaiseObjection, RespondToObjection, RuleOnObjection, RuleOnAdmissibility, RequestDisclosure,
        ChallengeClaim, SubmitClosingArgument, CastVerdictVote, DeliverVerdict, IssueCourtOrder,
        SubmitInvestigationReport, RequestPhaseChange, Pass], Field(discriminator="type")]

class PresentArgument(BaseModel):
    type: Literal["present_argument"]; speech: str = Field(max_length=2500)
    evidence_refs: list[EvidenceRef] = []; claim_refs: list[ClaimRef] = []
    presentation_hints: PresentationHints = PresentationHints()   # enums only
class QuestionWitness(BaseModel):
    type: Literal["question_witness"]; witness_id: PrincipalId; question: str
    purpose: Literal["direct","cross","redirect","recross"]; evidence_refs: list[EvidenceRef] = []
class SubmitEvidence(BaseModel):
    type: Literal["submit_evidence"]; evidence_id: EvidenceId; purpose: str; relevance_claim_refs: list[ClaimRef] = []
class RaiseObjection(BaseModel):
    type: Literal["raise_objection"]; target_event_id: EventId
    ground: Literal["leading","hearsay","relevance","speculation","badgering","asked_answered","foundation","other"]
    explanation: str
class RequestDisclosure(BaseModel):
    type: Literal["request_disclosure"]; target_ref: RecordRef   # must be on the record
    justification: str
class CastVerdictVote(BaseModel):
    type: Literal["cast_verdict_vote"]; round: Literal["initial","final"]; vote: Vote; findings: list[Finding]
```
`EvidenceRef = {evidence_id, locator?, quote?<=200 chars}`; quotes are matched verbatim by EvidenceIntegrityValidator.

## Role × phase × action matrix (excerpt)
| Action | Allowed roles | Phases | Extra rules |
|---|---|---|---|
| present_argument | Prosecutor, Defense | Opening, Closing(submit_closing), Prosecution/Defense case | one per turn token |
| question_witness | Prosecutor, Defense, Judge(rare) | Examination | purpose must fit side/order |
| give_testimony | Witness, Suspect | Examination | must answer pending question; boundary check |
| submit_evidence | Prosecutor, Defense | Evidence submission window | evidence must be granted to submitter, state `granted_private` |
| raise_objection | Opposing counsel | Objection window | one per question |
| rule_on_objection | Judge | pending objection | |
| rule_on_admissibility | Judge | submission under review | relevance and reliability notes separate |
| request_disclosure | Defense/Prosecution | Examination/Evidence | target must be on the record |
| cast_verdict_vote | Jurors | Jury phases | initial votes sealed until all committed |
| deliver_verdict | Judge | JUDICIAL_DECISION | |

## Validation of references (EvidenceIntegrityValidator)
1. Resolve ID in the **principal's authorized set** (PermissionService). Not found and not allowed produce the same `BAD_REFERENCE`. 2. Locator valid (page exists, timestamp inside media duration). 3. Quote verbatim-in-source after whitespace normalization; fuzzy only for OCR text with explicit tolerance flag. 4. Cited evidence must be admitted for record-facing arguments (opening/closing/jury).

## Pseudocode
```python
def validate(env):
    r = []
    r += schema.validate(env)           # blocking
    r += authz.check(env)               # blocking
    r += rules.check(env, state)        # blocking
    r += integrity.check(env)           # blocking
    r += semantic.advise(env)           # advisory, may escalate on hard categories
    record(env.action_id, r)
    return accept(env) if not any(x.blocking for x in r) else reject(r)
```

## Retry policy
Max 2 re-proposals per turn with the structured rejection appended to the context; then `pass`.
