# Multimodal Processing

Do not assume one model handles all modalities. Each stage is an interface with swappable engines. MVP: PDF, text, images. POST_MVP: audio, video.

Every upload passes the ING-002 gate before extraction: allow-listed extension plus magic number, UTF-8 text, size cap, PDF header/EOF/encryption/active-content checks, and a page cap. Rejected files are quarantined and never create evidence versions, documents, or chunks. ING-004 re-checks the real page count after parsing because the byte-level estimate can under-count pages hidden in object streams.

## PDFs
Text layer first. ADR-020 is still `UNDER EVALUATION`, so ING-004 defines the `DocumentParser` interface and ships a dependency-free baseline (`case_intelligence/ingest/pdf.py`): it follows the catalog page tree (including page objects in compressed object streams), decodes uncompressed/Flate/ASCII filters and PNG predictors, interprets `Tj`/`TJ`/`'`/`"`/`Td`/`Tm`/`T*`, and returns one record per page with its 1-based page locator. Pages with little or no extractable text (< `OCR_MIN_TEXT_CHARS`) are flagged `needs_ocr` for ING-005 (Tesseract MVP; PaddleOCR evaluated); ING-004 only flags, it does not OCR. Parsing re-checks the real page count against `MAX_PDF_PAGES` and enforces the upload/parser limits. Baseline limits: Type0/CID fonts and `/ToUnicode` CMaps are not decoded, text inside Form XObjects is not traversed, and the deadline is cooperative. Replacing the baseline with PyMuPDF/Docling/pypdfium2 is blocked on ADR-020; their licenses and behavior remain `UNVERIFIED`. Per-page records: text, OCR flag, confidence, page image reference. Tables via Docling `UNDER EVALUATION`. Locator = page (+bbox optional).

Text-layer pages then pass through ING-006 (`case_intelligence/ingest/chunk.py`): NFKC normalization, line-ending/control cleanup, de-hyphenation across line breaks, whitespace collapsing, and conservative repeated header/footer removal (a short first/last non-empty line repeated on at least three pages and 60% of pages). Chunks are page-local, so every `Locator(page, line)` is exact; headings and speaker/Q&A turns force boundaries; paragraphs are packed toward `CHUNK_TARGET_CHARS` and never exceed `CHUNK_MAX_CHARS`; overlap is word-aligned up to `CHUNK_OVERLAP_CHARS`. Each chunk carries its `evidence_version_id`, `source_kind`, extractor identity, and locator. Neighbors are navigated by `(document_id, chunk_index)`; `extracted_chunks` has no denormalized evidence-version or neighbor columns in `DATA_MODEL.md`, so the evidence version is inherited through the `documents` row. `chunk_and_persist` writes the document and chunks together, and `supersede_existing` links re-chunked rows through `supersedes_id`. After final chunk text assembly (including overlap), chunk text is scanned without alteration and suspicious instruction/tool-lure patterns receive the advisory `injection_suspect` annotation on `Chunk.annotations`; the text stays verbatim as data, and the annotation is not yet persisted because `extracted_chunks` has no annotations column. The hostile-input suite (`backend/tests/ingest/test_hostile_inputs.py`) asserts truncated-PDF quarantine, corrupt-PDF job failure status without partial rows, bounded rejection of oversized uploads, and verbatim data handling of injection text.

## Text and baseline extraction job (ING-014)
`POST /api/v1/cases/{case_id}/evidence` accepts PDFs, UTF-8 text/markdown, and images through the ING-002 gate and enqueues an EXTRACT job. The baseline `DefaultExtractHandler` (`case_intelligence/ingest/handlers.py`) extracts PDFs via `parse_evidence_version`/`PdfTextParser` and UTF-8 text/markdown via a digest-verified original read recorded as parser `stdlib-utf8-text` v0.1, then persists one `documents` row without committing (the job runner owns the savepoint). Image uploads are accepted and stored as immutable originals, but their EXTRACT job fails permanently with code `ocr_not_implemented` until ING-005/ING-007 provide OCR and caption engines; media types outside PDF/text/image fail with `unsupported_media_type`. Parser failures surface stable codes (for example `corrupt_pdf`), retryable parser timeouts map to `JobTimeout`, and a missing or digest-mismatched original fails with `original_missing`/`original_corruption`. Chunk and index stages are not yet wired to handlers.

## Images
OCR (text), caption/scene description via a vision model (capability-checked provider or local VLM), EXIF extraction (timestamps, device) kept as separate metadata, original reference. Output observations are **derived** with extractor confidence.

## Audio
faster-whisper transcription with word/segment timestamps; optional speaker diarization (OPTIONAL/RESEARCH; library choice `UNVERIFIED` — requires evaluation, possible gated models); chunks = speaker-turn or ≤30-s segments with `t_start/t_end`; language detection; confidence from ASR (logprob heuristics).

## Video
1. FFmpeg: extract audio → audio pipeline. 2. Scene/keyframe selection: scene-change detection plus fixed-interval fallback; **not every frame**. 3. Per keyframe: OCR (on-screen text such as clocks) and vision caption. 4. Build timestamped scene segments `[t_start,t_end]` with observations and linked keyframe images. 5. Clock handling: displayed timestamp (burned-in OCR) vs recording metadata kept separately; offset hypotheses with provenance. ING-008 defines `offset_seconds` as the amount the displayed clock is ahead of true time, so a CCTV clock 15 minutes ahead uses `offset_seconds = 900` and displayed 21:45 corrects to 21:30 while the original `displayed_time` stays intact; `build_timeline_time_fields` stores corrected `t_original`, displayed `t_displayed`, and the serialized time model/hypotheses in `source_ref`.

## Derived observation record
Implemented domain model in `backend/yourguilty/domain/models.py` (persisted through `backend/yourguilty/case_intelligence/provenance/observations.py`) mapped onto DB-003's existing `derived_observations` row without a schema change:
```python
class Observation(BaseModel):
    observation_id: ObservationId; evidence_version_id: EvidenceVersionId
    kind: Literal["ocr","caption","transcript","scene","entity"]
    locator: Locator; text: str
    provenance: Provenance        # tool/tool_version/model, inputs, source_evidence_version_id
    label: AccessLabel            # inherited least-permissive label
    confidence: float | None      # extractor confidence, not truth
    extracted_ts: datetime; supersedes_id: ObservationId | None
```
Mapping notes: the illustrative fields `evidence_id`, `extractor`/`extractor_version`, and `keyframe_ref` are represented without new columns. The evidence item is resolved through `evidence_version_id -> evidence_versions.evidence_id`; extractor identity lives in `provenance.tool`/`provenance.tool_version` and is surfaced by read-only `Observation.extractor`/`extractor_version` properties (with `provenance.model` carrying a model identifier if used); media-specific references currently supported (page/line/`t_start`/`t_end`/`frame_ts`/bbox) live in `locator`; there is no dedicated `keyframe_ref` column in `DATA_MODEL.md`, so explicit keyframe file references remain future schema scope. `text` is stored in `derived_observations.content`, while `locator`, `provenance`, and `label` serialize to JSON columns.

Persistence uses `persist_observation`/`load_observation` over `ObservationRepository` in the repository layer (DB-009 boundary). Callers pass `source_labels`, never a label: `inherit_observation_label` delegates composition to `PermissionService.label_for` and re-validates `is_at_least_as_restrictive` against every source so derived visibility can never widen (INV-05). `build_observation_provenance` always links the source evidence version in `inputs`; supplied provenance must match the evidence version and is normalized to include it. Reprocessing supports `supersedes_id` referencing an existing observation on the same evidence version (old rows remain, self-supersession rejected); persistence flushes without committing. `trace_observation_provenance` returns a metadata-only `ProvenanceTrace` across inputs, source versions, supersession, chunks, documents, and evidence/evidence versions (including original `sha256`/`file_uri` but never observation or chunk text), marking unresolved inputs and reporting depth/node caps via `truncated`.

Rules: observations never replace the original; low-confidence observations are marked and weighted lower; agents are told which items are derived; superseded observations stay stored but are linked by `supersedes_id`.

## Missing-step checklist (must exist before declaring a modality done)
hash/dedup · corrupt-file handling · language handling · confidence capture · time-metadata capture · deterministic ffmpeg arguments · resource limits · idempotent reprocessing · test fixtures.

## Hardware note
Local ASR + VLM + LLM + embeddings may exceed a limited-VRAM machine; run ingestion jobs sequentially and unload models between jobs (TASK-AUD-002 records the baseline).
