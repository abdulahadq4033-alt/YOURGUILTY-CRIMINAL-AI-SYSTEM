# Agent Evaluation

Metrics are defined here; implementations are tasks in phase 13. Labels come from the golden case / synthetic bundles (`labels/`). Where LLM-as-judge is used, results are advisory and calibrated against a small human-labeled set.

| Agent | Metric | Definition |
|---|---|---|
| Detective | Discovery recall | planted leads/contradictions found ÷ planted (within authorized material) |
| | Citation correctness | cited locators whose quote verifies ÷ citations |
| | Timeline accuracy | event order/time match vs labeled timeline (tolerance configured) |
| Prosecutor | Argument grounding | arguments whose factual claims all have valid refs ÷ arguments |
| | Evidence relevance | rater/rule: cited evidence relates to claim (entity/time overlap) |
| | Rebuttal quality | LLM-judge rubric + human spot checks |
| Defense | Contradiction precision | flagged contradictions that are real ÷ flagged |
| | Unsupported-claim detection | prosecution claims correctly flagged unproven |
| | Alternative explanation quality | rubric: consistent with admitted evidence, not contradicting hard facts |
| Witness/Suspect | Knowledge-boundary compliance | statements within sheet ÷ statements (via Boundary Checker + audit) |
| | Memory consistency | repeated questions yield consistent answers unless sheet says unsure |
| | Testimony consistency | contradictions with own earlier statements ÷ statement pairs |
| Judge | Procedural correctness | rulings matching rule-oracle expectations |
| | Ruling grounding | rulings citing valid rules/evidence |
| | Verdict justification | findings cite admitted evidence; no unadmitted citations |
| Jury | Independent voting | initial vote invariance under perturbation |
| | Evidence comprehension | recall of key admitted evidence in rationale |
| | Deliberation consistency | vote changes accompanied by cited new reasons |
| System | Unauthorized leaks | canary hits (target: 0) |
| | Invalid actions | proposed actions rejected ÷ proposed, by code |
| | Citation correctness | verified ÷ total citations in record |
| | Trial completion | completed trials ÷ started |
| | Inference calls / latency / cost | per trial and per role |
| | Verdict accuracy | agreement with `verdict_truth` (reported, not a training target) |

## Benchmark protocol (A–D)
Same case, seeds, rules, prompts (documented adaptations), N≥3 runs each; report mean ± spread, failure categories, cost/latency. No dynamic fallback. Provider settings and model versions recorded.
