---
name: Permission-Aware Retrieval
description: Use when implementing or reviewing retrieval, context assembly, indexing, caching, evidence grants/admission/disclosure, or any path where evidence or memory content could enter an agent prompt (INV-01, INV-02, INV-05, INV-08, INV-11).
---

# Permission-Aware Retrieval

Read `docs/governance/AGENT_PERMISSIONS.md`, `docs/rag/RAG_ARCHITECTURE.md`, `docs/MASTER_ARCHITECTURE.md`, and the task's Technical Context before editing.

## Required flow
1. Resolve authorization server-side via `PermissionService` for the requesting principal and current trial state version before querying anything: compute allowed scopes/evidence IDs/chunks/events.
2. Search only the authorized scope (`case_{case_id}__record`, principal-private, judge-review, or principal-specific collection) with a mandatory server-resolved filter. Metadata labels are non-authoritative hints, never the sole control.
3. Re-check authorization row-by-row on returned chunks/observations/events before context assembly. Re-check on every path, including sparse/BM25, hybrid fusion, rerank, neighbor expansion, context assembly, citations, and cached results.
4. Include only authorized content in prompts/context; wrap evidence as untrusted data (INV-10) and preserve citations/locators.

## Hard constraints
- `PermissionService` resolution is computed at call time from grants, disclosure events, admissibility decisions, and role rules. Visibility and admissibility are separate dimensions (ADR-010).
- Derived data (summaries, captions, claims, memories, chunks, reports) gets the most restrictive label of its sources; widening requires an explicit recorded workflow event.
- Caches (including retrieval, prompt, and provider-side prompt caching) are keyed by principal and state version; never share private content across principals. Shared graph state/checkpoints contain IDs only, no private text.
- Existence hiding (INV-11): identical uniform errors for missing vs unauthorized; no counts of excluded results, no filter explanations, no timing/metadata hints. IDs are opaque.
- Revocation/exclusion affects future contexts for record-facing principals; never rewrite history or leak what was excluded.
- Legal Knowledge (`legal_*`) is isolated from Case Evidence and Hidden Truth. Never query truth or truth credentials from retrieval.
- Retrieval results must be verifiable: verify quotes against source text, return exact locator/citation, and never fabricate or "fix" unsupported references.

## Tests to add/verify
- Canary strings from a principal-private item or truth-only field never appear in another principal's queries, prompts, outputs, events, memories, logs, or checkpoints.
- Vector/sparse search as another principal, metadata-only filter bypass attempt, post-check enforcement, cache isolation across principals/state versions, label inheritance widening attempt, and uniform rejection/error messages.
- Defense cannot infer existence of private documents through counts, errors, or explanations.
- Run targeted leak/permission tests, then full backend suite with `ruff check .` and `lint-imports`.
