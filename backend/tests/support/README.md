# Test support fixtures

Shared, public-schema-only fixtures for database, permission, repository, and harness tests.
Nothing here imports `yourguilty.truth` or reads truth credentials (INV-03).

## One-call golden case

```python
from tests.support.fixtures import create_test_session, load_golden_case

def test_something():
    with create_test_session() as session:
        golden = load_golden_case(session)
        prosecutor = golden.principal("prosecutor")
        police_report = golden.evidence("police_report")
        ...
```

`load_golden_case` creates in one call:

- the owner user and one fictional case + trial,
- seven principals: `prosecutor`, `defense`, `judge`, `detective`, `witness`, `suspect`, `juror`,
- three evidence rows with no versions/documents/chunks (`police_report`, `witness_statement`, `scene_photo`),
- the initial grant distribution: prosecution-private material plus detective assignment, and the witness statement held by the defense/witness/detective.

Access it through the returned `GoldenCase`:

| Member | Meaning |
|---|---|
| `case_id`, `trial_id`, `owner_id` | created identifiers |
| `principals` | role key → principal id (`Mapping`) |
| `evidence_ids` | fixture key → evidence id (`Mapping`) |
| `principal(key)` / `evidence(key)` | lookup that raises `KeyError` on a typo |

## Lower-level factories

Use these when the golden shape is wrong for a test:

- `create_test_engine(url="sqlite+pysqlite:///:memory:")` — all app tables, foreign keys ON.
- `create_test_session()` — context manager yielding a session and disposing the engine.
- `create_case(session, ...)`, `create_trial(session, case_id, ...)`
- `create_principals(session, case_id, prefix="prin_golden")`
- `create_evidence(session, case_id, ..., owner_principal_id=...)`
- `grant_evidence(session, evidence_id, principal_id, granted_by_event_id=None)`

All factories flush so foreign-key dependencies resolve in order. Evidence starts **empty**:
add `EvidenceVersionRow` / `DocumentRow` / `ExtractedChunkRow` explicitly when a test needs
content, and only through the ingestion layer in production code.

## Canary leak harness

```python
from tests.support.canary import run_gate_g1, seed_canary_case
from tests.support.fixtures import create_test_session

with create_test_session() as session:
    case = seed_canary_case(session)
    assert run_gate_g1(session, case) == []
```

`seed_canary_case` plants `CNR-<hex>` tokens in prosecution/defense-private chunks and private
events, and generates a truth-only token that is never written to the app schema. `run_gate_g1`
scans every role plus the spectator through `PrincipalScopedRepository`, fails on foreign or
truth canaries, and verifies each expected reader actually receives its canary. Use
`scan_artifacts` / `assert_no_canaries` for prompts, outputs, memories, logs, and checkpoints
later (nested dict/list values are serialized before scanning).

## Constraints

- Public schema only; never create or query `truth.*` rows here.
- Fixtures grant access through `evidence_grants` (the authoritative ACL), never by
  metadata filters alone.
- Evidence ids are generated per call so multiple golden cases can coexist in one session;
  always use the returned `GoldenCase` mappings instead of hard-coding ids.
