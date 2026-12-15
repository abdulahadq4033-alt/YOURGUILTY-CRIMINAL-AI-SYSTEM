# TASK-ING-008: Time model implementation

Status: COMPLETED
Priority: HIGH
Phase: 3
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
TimeSet, TimeValue, ClockOffsetHypothesis storage and helpers.

## Technical Context
Evidence ingestion (rag/EVIDENCE_INGESTION.md, MULTIMODAL_PROCESSING.md, EVIDENCE_PROVENANCE.md). Related documents: rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md.

## Dependencies
[TASK-DB-003](../phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md)

## Implementation Steps
1. Implement helpers to parse and store times with confidence
2. Offset hypotheses with provenance
3. Corrected-time computation that never overwrites displayed time

## Expected Files / Modules
backend/yourguilty/case_intelligence/provenance/time.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Original and corrected times coexist
- [x] Hypotheses carry support references

## Testing Requirements
Tests incl. 15-minute-ahead CCTV clock scenario. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/EVIDENCE_INGESTION.md, rag/MULTIMODAL_PROCESSING.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Parsers run with limits; never index before a label exists; originals are immutable.

## Completion Report
Implemented the time-model helpers in `backend/yourguilty/case_intelligence/provenance/time.py` (exported from `backend/yourguilty/case_intelligence/provenance/__init__.py`), with 19 tests in `backend/tests/test_provenance_time.py`.

What was implemented:
- **Parsing with confidence (bounded)**: `parse_time_value` parses ISO dates, ISO datetimes with optional `Z`/`±HH:MM` offsets, 24-hour `HH:MM[:SS]`, and 12-hour `H[:MM[:SS]] AM/PM` into the shared `TimeValue` with precision (`day`/`hour`/`minute`/`second`), timezone label, confidence in `[0, 1]`, and source. Time-only values use a caller `reference` date (default deterministic `1970-01-01` sentinel) and inherit reference/default timezone rules. `extract_times` scans bounded content (`max_scan_chars`, `max_results`), prefers the longest non-overlapping match (so an ISO datetime is not split into date/time), skips invalid combined timestamps without leaking a time-only match, and returns `ExtractedTime` records with line `Locator` and verbatim `raw_text`.
- **TimeSet/TimeValue storage mapping**: `time_set_to_storage`/`time_set_from_storage`, `hypotheses_to_storage`/`hypotheses_from_storage`, and `time_model_to_storage`/`time_model_from_storage` provide strict JSON-safe-dict round trips for the existing JSONB metadata fields (`TimeModelBundle` = `TimeSet` + `offset_hypotheses`), preserving all separate timestamps, confidences, locators, and support refs. `build_timeline_time_fields` maps a correction onto the existing `events_timeline` columns: corrected time in `t_original`, unchanged displayed time in `t_displayed`, combined confidence in `t_confidence`, and the serialized time model/hypotheses plus caller refs in `source_ref["time_model"]`. `format_clock_offset_note` formats `evidence_versions.clock_offset_note`. No new table or migration was added because `DATA_MODEL.md` defines no dedicated hypothesis/time-set table; DB-003's separate timestamp columns remain the source for evidence-version `recorded_at`/`document_created_at`/`uploaded_at`.
- **Offset hypotheses with provenance**: `create_clock_offset_hypothesis` validates fields and requires at least one `EvidenceRef` support reference. `select_clock_offset_hypothesis` filters by evidence id/min confidence and breaks ties deterministically. `provenance_for_hypothesis` builds a `Provenance` record whose `inputs` list the hypothesis evidence item, every support-reference evidence id, and any extra inputs (deduplicated, order preserving).
- **Corrected times never overwrite originals**: sign convention is documented (`offset_seconds` = amount the displayed clock is ahead of true time; `true = displayed - offset`). `apply_clock_offset`, `correct_time_value`, `correct_displayed_time`, and `resolve_time_correction` return new objects; `TimeCorrection` carries the untouched original/`displayed_time` alongside the corrected `TimeValue` and the hypothesis. Corrected confidence is `original.confidence * hypothesis.confidence`.
- **15-minute-ahead CCTV scenario tested**: displayed `2026-12-10 21:45 UTC` with `offset_seconds=900`, basis "matches door log entry E12", and a door-log `EvidenceRef` support yields corrected `21:30 UTC`, confidence `0.98 * 0.9`, support refs preserved, `time_set.displayed_time` still `21:45`, and timeline storage rows with `t_original` 21:30 and `t_displayed` 21:45 plus the hypothesis chain in `source_ref`. Also tested negative offset (clock behind), deterministic hypothesis selection, provenance inputs, JSON/storage round trips, validation/limits, and timeline fallbacks.

Files changed:
- Added `backend/yourguilty/case_intelligence/provenance/__init__.py`, `backend/yourguilty/case_intelligence/provenance/time.py`, `backend/tests/test_provenance_time.py`
- Updated `docs/rag/EVIDENCE_PROVENANCE.md`, `docs/rag/EVIDENCE_INGESTION.md`, `docs/rag/MULTIMODAL_PROCESSING.md`
- Updated `docs/tasks/phase-03-evidence-ingestion/TASK-ING-008-time-model-implementation.md` and `docs/tasks/MASTER_TASK_TRACKER.md`

Tests run:
- `.\.venv\Scripts\python.exe -m pytest tests\test_provenance_time.py -q` → 19 passed
- `.\.venv\Scripts\python.exe -m pytest -q` → 261 passed, 4 skipped
- `.\.venv\Scripts\ruff.exe check .` → All checks passed!
- `.\.venv\Scripts\lint-imports.exe` → Contracts: 6 kept, 0 broken.

Acceptance criteria:
- [x] Original and corrected times coexist (`TimeCorrection` keeps both; `TimeSet.displayed_time` is never mutated; `events_timeline` stores corrected `t_original` and displayed `t_displayed`).
- [x] Hypotheses carry support references (`create_clock_offset_hypothesis` requires at least one `EvidenceRef`; serialization/provenance/timeline storage preserve them; domain model remains backward compatible for legacy/manual construction).

Deviations / scope notes:
- Storage uses existing columns/JSON metadata rather than a new table because `DATA_MODEL.md` has no time-set or hypothesis table; the JSON payload contract is ready for ING-009 observations, chunk metadata, and RAG-010 temporal retrieval.
- Parsing covers explicit, unambiguous formats only (no locale-dependent `DD/MM/YYYY` guessing); locale-specific extraction can be layered on if needed.
- Sign convention and confidence combination (`original.confidence * hypothesis.confidence`) are defined in the module/docs because the spec left them implicit.

Open issues / follow-ups:
- ING-009 should persist `TimeModelBundle`/`Provenance` in `derived_observations.provenance` where observations need timing; RAG-001/RAG-010 should carry `timestamps`/`offset_hypotheses` in chunk metadata and use `t_original` vs `t_displayed` for temporal retrieval.
- No dedicated hypothesis table exists; if queries need indexed hypothesis filtering beyond JSON payloads, open a DB task/proposal rather than duplicating hypotheses.
