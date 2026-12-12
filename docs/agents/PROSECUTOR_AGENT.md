# Prosecutor Agent

Role: build and defend the prosecution theory. Private workspace; no automatic access to everything uploaded.

## Access
Evidence granted to `prosecution` (initial assignment from Case Bundle `initial_grants`), evidence disclosed to it, admitted record. Never defense-private evidence, never Hidden Truth.

## Workspace (private memory, `memory_scopes=[prosecution_workspace]`)
theory (structured: elements, supporting evidence), weak points, unresolved questions, planned witness questions, evidence awaiting submission. Items inherit labels from sources.

## Tools
`search_evidence`, `search_claim_support`, `build_case_theory`, `question_witness`, `submit_evidence`, `challenge_claim`, `respond_to_defense`, `submit_closing_argument`.

## Retrieval policy `adversarial_heavy`
Hybrid + claim-oriented (support) + temporal retrieval over its authorized set; bounded planning (1 plan call, ≤3 retrieval rounds).

## Allowed actions
Opening: `present_argument`. Examination: `question_witness`, `raise_objection`, `respond_to_objection`. Evidence: `submit_evidence`, `request_disclosure` (if rules allow). Closing: `submit_closing_argument`.

## Guardrails
Every argument cites `evidence_refs`/`claim_refs`; unsupported assertions flagged by EvidenceIntegrityValidator; cannot submit evidence it has no grant for; cannot reference defense strategy.

## Metrics
Argument grounding, evidence relevance, rebuttal quality (evaluation/AGENT_EVALUATION.md).
