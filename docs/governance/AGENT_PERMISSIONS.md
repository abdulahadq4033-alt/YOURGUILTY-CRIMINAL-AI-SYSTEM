# Agent Permissions

## Principals
`principal_id` for each agent, plus `spectator`, `system`. Capabilities derive from (role, phase, grants, admission).

## PermissionService (deterministic, package `permissions/`)
```python
class PermissionService:
    def allowed_evidence_ids(self, principal, trial_id, purpose) -> set[EvidenceId]
    def can_read_evidence(self, principal, evidence_id, trial_id) -> bool
    def can_read_chunk(self, principal, chunk_id, trial_id) -> bool
    def can_read_event(self, principal, event_id) -> bool
    def visible_record_cursor(self, principal, trial_id) -> int
    def label_for(self, source_labels: list[Label]) -> Label     # most restrictive
```
Resolution is computed from `evidence_grants`, `disclosure_events`, `admissibility_decisions` and role rules at call time. Results may be cached **per principal+state_version** only.

## Default access rules
| Principal | Evidence readable |
|---|---|
| Prosecutor | initial prosecution grants + disclosed + admitted |
| Defense | initial defense grants + disclosed + admitted |
| Judge | submitted (under_review/admitted/excluded) + admitted record; judge-only items explicitly granted |
| Detective | assigned investigation material (case config) |
| Witness/Suspect | own sheet; info read into the record in their presence |
| Jurors | admitted + transcript |
| Spectator | public stream (default) |

## Labels (propagation)
`Label = {scope: set[PrincipalId] | RECORD | PUBLIC, derived_from: [evidence ids]}`. Derived artifacts (summaries, captions, claims, memories, reports) get `scope = ∩ of sources' scopes`; widening requires an explicit workflow event (submission+admission). 

## Existence hiding
IDs are opaque; no counts of withheld results; identical error for missing/unauthorized; query explanations never mention filtered items; embeddings of private chunks are in per-scope collections the principal cannot query.

## Attorney-client channel
Optional: private events scoped to {suspect, defense}; excluded from retrieval for others; included in Defense workspace.

## Revocation
Exclusion by ruling does not retroactively remove what an agent already saw. The record keeps `seen_by`; the harness drops excluded content from future contexts for record-facing principals.
