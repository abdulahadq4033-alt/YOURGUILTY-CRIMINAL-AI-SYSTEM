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

### Derived observation provenance (ING-009)
`backend/yourguilty/case_intelligence/provenance/observations.py` implements derived-observation creation, persistence, label inheritance, and provenance traversal over the shared domain `Observation`, `Provenance`, and `AccessLabel` models:
- **Label inheritance**: `inherit_observation_label(source_labels, permissions=...)` delegates label composition to `PermissionService.label_for` (the least-permissive scope/principal intersection, with `derived_from` unioned across sources), then independently checks every source with `is_at_least_as_restrictive`. `create_observation` and `persist_observation` accept `source_labels` and no caller-supplied `label`; empty/invalid source labels or a helper result that would widen visibility fail closed with `ObservationError`. Because `PermissionService.label_for` composes labels without database access, `inherit_observation_label` uses a session-less service when none is supplied.
- **Provenance builder**: `build_observation_provenance` records `source_evidence_version_id`, `produced_by`, `tool`/`tool_version`/`model`, an optional locator, and `created_at`, and always prepends/deduplicates the source evidence version in `inputs`. When `create_observation` receives a prebuilt `Provenance`, its source evidence version must match the observation's `evidence_version_id`, and `inputs` is normalized to include that version.
- **Persistence and supersession**: raw observation/evidence/chunk ORM access stays in `store/repositories/observations.py` (DB-009 boundary). `persist_observation`/`ObservationRepository` validate an existing evidence version, a unique observation id, and an optional `supersedes_id` that must reference an existing observation on the same evidence version (self-supersession is rejected). Persistence flushes but never commits; superseded rows remain intact. No schema change is required by DB-003: `Observation.text` maps to `derived_observations.content`, `locator`/`provenance`/`label` serialize to their JSON columns, extractor fields live in `provenance.tool`/`provenance.tool_version`, and `confidence`/`extracted_ts`/`supersedes_id` map to existing columns.
- **Traversal**: `trace_observation_provenance(session, observation_id, max_depth=..., max_nodes=...)` returns a metadata-only `ProvenanceTrace` (`ProvenanceNode`/`ProvenanceEdge` records plus `unresolved_inputs` and `truncated`) or `None` when the root is missing. It follows provenance inputs, the source evidence version, `supersedes`/`superseded_by` links, chunks (which reach their evidence version through `documents`), documents, evidence, and evidence versions. Node metadata includes the original file's `sha256` and `file_uri` plus extractor metadata, but never observation `content` or chunk `text`. Missing artifacts become `unresolved` nodes (declared inputs are also listed in `unresolved_inputs`), cycles are visited once, and `max_depth`/`max_nodes` bounds mark `truncated`.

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

### Time-model implementation (ING-008)
`backend/yourguilty/case_intelligence/provenance/time.py` implements the helpers over the shared domain models:
- **Parsing**: `parse_time_value` parses bounded ISO dates/datetimes (optional timezone offsets), 24-hour clock times, and 12-hour AM/PM times into a `TimeValue` with precision, timezone label, confidence in `[0, 1]`, and source. Time-only values use a caller-supplied reference date (or the `1970-01-01` sentinel) and inherit reference/default timezone rules. `extract_times` scans bounded content (`max_scan_chars`, `max_results`), prefers the longest non-overlapping match, and returns `ExtractedTime` records with line locators and verbatim raw text.
- **Offset convention and corrected times**: `ClockOffsetHypothesis.offset_seconds` is the amount the displayed clock is **ahead of** true time (`displayed = true + offset`; `true = displayed - offset`). A CCTV clock 15 minutes ahead has `offset_seconds = 900`, so displayed 21:45 corrects to 21:30. `correct_time_value`/`correct_displayed_time`/`resolve_time_correction` return a `TimeCorrection` containing the untouched original/`displayed_time` and a new corrected `TimeValue` (confidence = original confidence × hypothesis confidence). `create_clock_offset_hypothesis` requires at least one `EvidenceRef` support reference; `provenance_for_hypothesis` builds a `Provenance` record whose `inputs` list the evidence item and support refs.
- **Storage**: `DATA_MODEL.md` defines separate `evidence_versions` timestamp columns and no dedicated hypothesis table. Time sets and hypotheses serialize strictly to JSON-dict payloads via `time_model_to_storage`/`time_model_from_storage` (for chunk metadata, `derived_observations.provenance`, or `events_timeline.source_ref`), and `build_timeline_time_fields` maps a correction onto `events_timeline` with corrected time in `t_original`, displayed time in `t_displayed`, combined confidence in `t_confidence`, and the serialized time model in `source_ref["time_model"]`. `format_clock_offset_note` formats the existing `evidence_versions.clock_offset_note` text column.

## Citation format
`[ev_031 | video_03.mp4 | 00:01:32.5–00:01:47.2]`, `[ev_014 | police_report.pdf | p.4]`, transcript lines `[stmt_07 | line 12]`. Verified quotes ≤200 chars. Derived citations show `derived: caption (conf 0.83)`.
