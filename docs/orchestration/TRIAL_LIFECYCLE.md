# Trial Lifecycle (19 steps)

| # | Step | Executor | Deterministic? | Outputs |
|---|---|---|---|---|
| 1 | Case creation | API + user | yes | `cases` row, config (jury_mode, rules, jurisdiction profile) |
| 2 | Truth Engine execution | Truth Engine | generation probabilistic, validation deterministic | Truth Package (hidden), Case Bundle |
| 3 | Character & evidence generation | Truth Engine | as above | characters, evidence files, statements |
| 4 | Evidence ingestion | ingestion workers | mostly | evidence_versions, chunks, derived observations (with provenance) |
| 5 | Initial information distribution | Truth Engine publisher + PermissionService | yes | `evidence_grants`, knowledge sheets, memory seeds |
| 6 | Investigation | Detective subgraph | LLM + bounded | investigation reports (derived, labeled) |
| 7 | Suspect interview | subgraph | LLM | on-record interview statements |
| 8 | Opening statements | Prosecutor, Defense | LLM | `present_argument` events |
| 9 | Witness examination | `examination` subgraph | LLM + checks | testimony, claims |
| 10 | Cross-examination | same | | |
| 11 | Suspect examination | same | | |
| 12 | Evidence submission | `evidence_submission` | workflow deterministic, ruling LLM | submissions, admission decisions, disclosures |
| 13 | Objections | `objection_review` | | rulings |
| 14 | Judicial rulings | Judge via executor | LLM proposes, backend applies | `rulings` |
| 15 | Closing arguments | Prosecutor, Defense | LLM | `submit_closing_argument` |
| 16 | Jury independent evaluation | `jury` | LLM parallel | sealed initial votes |
| 17 | Jury deliberation | `jury` | LLM | deliberation records, final votes |
| 18 | Final judicial decision | Judge | LLM + validation | `Verdict` |
| 19 | Verdict report | report generator | deterministic assembly | report: timeline of rulings, admitted evidence, citations, jury votes, (post-trial, optional) comparison with hidden truth for evaluation |

## Evidence workflow states
`registered` → `granted_private(owner)` → `submitted` → `under_review` → `admitted` | `excluded` → (`disclosed` events are orthogonal: grants to opposing side or jury). Admission to the record grants read access to record principals (Judge, jury, both sides).

## Post-trial reveal (optional)
After `VERDICT_REPORT`, a spectator "reveal" view may show the Truth Package comparison, generated only by the evaluation module (never during the trial).
