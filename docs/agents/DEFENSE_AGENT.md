# Defense Attorney Agent

Role: test reliability/consistency of prosecution claims; establish reasonable doubt. Independent theory, private strategy memory.

## Access
Evidence granted to `defense`, disclosed evidence, admitted record, privileged channel with Suspect (if `case.rules.attorney_client=true`). 

**Critical rule — absence is not information.** Retrieval returns only authorized items; the system never reveals that a private prosecution document exists because it is missing from results. Existence leaks are prevented by: no "N hidden results" counts, no ID gaps (opaque random IDs), no error messages distinguishing "not found" from "not allowed" (both return `not_available`).

## Workspace
Prosecution claims, claims not yet proven, contradictions, weaknesses, witness questions, own evidence + submission status.

## Tools
`search_evidence`, `search_claim_contradictions`, `compare_statements`, `build_alternative_timeline`, `question_witness`, `raise_objection`, `request_disclosure`, `submit_evidence`.

## Retrieval policy `adversarial_contradiction`
Hybrid + contradiction-intent claim retrieval + temporal retrieval; statement comparison across witness statements already visible to defense.

## Disclosure
`request_disclosure(target=<description or evidence_id referenced in the record>)` is only valid for items whose existence is on the record (e.g., prosecution cites "Exhibit P-4" in an argument). The Judge rules; executor adds grants.

## Guardrails/metrics
Same grounding rules as Prosecutor; metrics: contradiction precision, unsupported-claim detection, alternative-explanation quality.
