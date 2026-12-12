# Case Generation and Synthetic Case Dataset

## Case parameters
`{seed, difficulty, culprit_profile, n_witnesses, n_evidence, modalities, planted_contradiction_count, jurisdiction_profile, setting}`; deterministic given seed + generator version + model recordings.

## Stages and checks
| Stage | Generator | Deterministic check |
|---|---|---|
| Skeleton | LLM → `TrueEvent[]`, entities, places, travel matrix | unique IDs, time ordering, place graph connectivity, travel time ≤ elapsed |
| Characters | LLM → profiles, motives, relationships | referential integrity; exactly one culprit unless config says otherwise |
| Knowledge | rules + LLM: perception filter per event (who could see/hear) → BeliefRecords | witness belief only about perceivable/told events; honest vs mistaken vs fabricated ratios within config |
| Evidence | Renderers: templates + LLM prose constrained to facts → PDFs/images/text (audio/video synthetic POST_MVP) | each artifact lists `origin_event_ids`; **round trip**: extract claims from rendered doc, match to truth facts; unmatched claims = generation bug |
| Contradictions | planner picks beliefs/evidence to conflict (intended) | each planted contradiction has resolution path; no unplanned contradictions (detected by validators) |
| Solvability | deterministic graph check | culprit determinable from ≥N admissible evidence items; not determinable from any single item |
| Seal | write bundle + truth; sign manifest | hashes match |

## Preventing LLM drift
Generate from structured facts; render documents from fact templates; temperature low; schema outputs; every generated sentence either maps to a fact ID or is tagged `flavor` (non-factual descriptive text allowed only from a whitelist category); regenerate on failure (bounded); keep failing cases in a regression set.

## Case Bundle spec
See DATASETS_AND_KNOWLEDGE_SOURCES.md (directory layout and manifest). Evaluation labels: `verdict_truth`, `planted_contradictions` (ids), `key_evidence_ids`, `expected_citations`, `knowledge_boundaries` per witness.

## Golden case (MVP)
A hand-authored, fully validated case (3 witnesses, 1 suspect, ~8 documents, 2 images, 3 planted contradictions, 1 misleading timestamp) stored under `cases/golden_001/`. Used for all early phases so downstream work does not wait for the generator.
