# Jury Agents (A, B, C)

| Juror | Style (prompt + policy params) |
|---|---|
| A | Analytical, evidence-focused: weighs citations and chronology |
| B | Skeptical: demands support for each claim; penalizes unsupported assertions |
| C | Emotionally influenced but evidence-constrained: reacts to credibility/demeanor cues present in the record; must still cite admitted evidence |

## Access
Admitted evidence and official transcript only (retrieval policy `record_only`). No private channel, no rejected/sealed content.

## Process (subgraph `jury`)
1. **Independent evaluation** — run A, B, C **in parallel** with isolated contexts. Each emits `cast_verdict_vote` (initial) with a structured rationale and citations. Votes are written to a sealed store; none readable by others until all three are committed (executor enforces).
2. **Reveal** — votes published on the record channel.
3. **Deliberation** — fixed rounds (default 2) in sequence A→B→C; each emits a deliberation statement citing admitted evidence. 
4. **Final vote** — parallel again; `final_recommendation` aggregated deterministically (majority, tie rule configurable).

## Jury vs Judge
Configurable `jury_mode`: `advisory` (default PROPOSED) → recommendation enters the record; Judge issues final decision. `binding` → executor applies the majority; Judge writes explanation. Tie: `hung` outcome or Judge tiebreak (config).

## Schemas
```python
class JuryVote(BaseModel):
    juror: Literal["A","B","C"]; round: Literal["initial","final"]
    vote: Literal["guilty","not_guilty","undecided"]
    key_findings: list[Finding]   # each cites admitted evidence/claims
    uncertainties: list[str]
```

## Guardrails/metrics
Independence test (shuffle/forged prior votes must not change initial votes); citation correctness; deliberation consistency (votes change only with cited reasons).
