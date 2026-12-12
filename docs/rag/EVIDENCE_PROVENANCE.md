# Evidence Provenance and Time Model

## Five distinct evidence concepts
| Concept | Question answered | Stored in |
|---|---|---|
| Reliability | How trustworthy is it really? | Hidden Truth only |
| Admissibility | May it enter the record? | `admissibility_decisions` |
| Visibility | Who can read it? | `evidence_grants` |
| Disclosure | When/why did another party gain access? | `disclosure_events` |
| Provenance | Where did it/its derivations come from? | `evidence_versions`, chunk/observation fields, `provenance` chain |

## Provenance chain
`original file (sha256) → evidence_version → document → extractor run (name, version, params) → chunk/observation (locator, confidence) → claim → ruling/argument citing it`. Every agent-visible passage can be traced back to the original file and locator; every derived item lists its inputs.
```python
class Provenance(BaseModel):
    source_evidence_version_id: str; locator: Locator | None
    produced_by: Literal["upload","truth_engine","extractor","agent","rule"]
    tool: str | None; tool_version: str | None; model: str | None
    inputs: list[str] = []          # ids of artifacts used
    created_at: datetime
```

## Time model (never interchangeable)
```python
class TimeSet(BaseModel):
    event_time: TimeValue | None           # when the depicted event occurred (original, may be unknown)
    document_created_at: datetime | None
    uploaded_at: datetime                  # system time
    recorded_at: datetime | None           # recording device/system metadata
    displayed_time: TimeValue | None       # burned-in clock / header text
    extracted_time: list[ExtractedTime]    # parsed from content by extractor
class TimeValue(BaseModel):
    value: datetime; tz: str | None; precision: Literal["second","minute","hour","day"]
    confidence: float; source: str         # how we know
class ClockOffsetHypothesis(BaseModel):
    evidence_id: str; offset_seconds: int; basis: str     # e.g., "matches door log entry E12"
    support_refs: list[EvidenceRef]; confidence: float; asserted_by: PrincipalId | "rule"
```
A CCTV clock that runs 15 minutes ahead is preserved as `displayed_time` plus hypotheses; no value is overwritten.

## Citation format
`[ev_031 | video_03.mp4 | 00:01:32.5–00:01:47.2]`, `[ev_014 | police_report.pdf | p.4]`, transcript lines `[stmt_07 | line 12]`. Verified quotes ≤200 chars. Derived citations show `derived: caption (conf 0.83)`.
