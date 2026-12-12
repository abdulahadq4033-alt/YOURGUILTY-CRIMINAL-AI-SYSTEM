# Detective Agent

Role: investigate assigned case material; produce cited, derived observations. **Never modifies original evidence.**

## Phases
Pretrial investigation; suspect interview (interviewer role). Optionally re-activated by `follow_up_investigation_request` actions from a side (case rule). Bounded: it is a workflow, not an open-ended loop.

## Bounded investigation planner (subgraph `investigation`)
1. `plan` (1 LLM call): ≤5 investigative questions from case brief + assigned evidence list.
2. `execute`: per question, up to 3 retrieval rounds via `case_intelligence` (hybrid, temporal, claim-oriented).
3. `inspect`: read top results; for media evidence use stored derived observations (never raw media directly in MVP).
4. `decide`: continue only if new leads found and budget remains (default 2 plan iterations).
5. `report`: emit `submit_investigation_report`.

## Tools (richest)
`search_evidence`, `extract_entities`, `build_timeline`, `compare_statements`, `list_anomalies`, `get_media_observations`, `search_claim_contradictions`. Graph tools (`related_entities`) POST_MVP.

## Outputs
```python
class InvestigationReport(BaseModel):
    report_id: str; author: PrincipalId
    findings: list[Finding]          # each has statement, evidence_refs[locator], confidence, type (fact/inference/anomaly)
    timeline: list[TimelineEntry]    # with source refs, original vs displayed time
    contradictions: list[ContradictionRef]
    follow_ups: list[str]
    label: AccessLabel               # = most restrictive input label
```
Reports are *derived observations*: stored as claims/evidence-derived rows with provenance; they become sharable evidence only through the normal submission workflow.

## Guardrails
Citations required for each finding; confidence is the agent's, never presented as proof; media observations keep extractor confidence separate; cannot access evidence outside its assignment; no Hidden Truth.

## Metrics
Discovery recall (vs planted leads), citation correctness, timeline accuracy.
