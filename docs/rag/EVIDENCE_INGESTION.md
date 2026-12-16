# Evidence Ingestion

Package `case_intelligence/ingest/`. Runs as jobs (in-process worker in MVP; ARQ/Celery only if ADR-007 changes). Inputs come from the Truth Engine bundle (MVP) or user uploads (POST_MVP; no ground truth for uploads).

## Stages
```mermaid
flowchart LR
  U[file] --> V[Validate: type,size,safety]
  V --> H[Hash + dedup + store original]
  H --> P{media type}
  P -->|pdf| PDF[Text layer / OCR fallback]
  P -->|image| IMG[OCR + caption]
  P -->|audio| AUD[ASR + diarization opt]
  P -->|video| VID[audio + keyframes + OCR + captions]
  PDF --> N[Normalize + chunk with locators]
  IMG --> N
  AUD --> N
  VID --> N
  N --> M[Attach metadata, labels, provenance]
  M --> E[Embed + index dense and sparse into scoped collection]
```
1. **Validate**: extension+magic-number allow-list, size cap, page cap, parser timeouts; reject/quarantine corrupt files (status `failed` with reason).
2. **Hash & store**: sha256; originals immutable under `data/originals/<case>/<sha256>`; `evidence_versions` row.
3. **Extract** per modality (MULTIMODAL_PROCESSING.md). PDF text-layer extraction preserves page numbers and flags thin/empty pages for OCR.
4. **Normalize**: Unicode NFKC, line-ending/control cleanup, de-hyphenate across line breaks, collapse whitespace, and strip short repeated margin lines (first/last non-empty line only, on at least three pages and 60% of pages); page numbers and OCR flags are preserved.
5. **Chunk**: page-local structure-aware chunks (paragraph/section; headings and speaker/question-answer turns force boundaries); target `CHUNK_TARGET_CHARS`, hard `CHUNK_MAX_CHARS`, and word-aligned `CHUNK_OVERLAP_CHARS`; values are configurable (the best defaults are `UNVERIFIED` and remain tunable). Every chunk keeps its `evidence_version_id`, exact `Locator(page, line)`, `source_kind`, extractor identity, and neighbors for context assembly. After final chunk text assembly (including overlap), the chunker runs a conservative detector and attaches the advisory `injection_suspect` value to `Chunk.annotations` when prompt-injection/tool-lure patterns match; evidence text is never stripped, executed, or interpreted. Annotations are metadata-only and are not yet persisted because DB-003 `extracted_chunks` has no annotations column (see `ARCHITECTURAL_DECISIONS.md` open issues).
6. **Metadata**: see schema; `label` initially = evidence label (owner scope). Time metadata uses the ING-008 helpers in `case_intelligence/provenance/time.py`: parsed/extracted and displayed times carry precision, confidence, and source; evidence-version columns keep `recorded_at`/`document_created_at`/`uploaded_at` separate; the full `TimeSet` and any offset hypotheses serialize to JSON metadata (`timestamps` + `offset_hypotheses`) without overwriting displayed values.
7. **Embed/index**: only after label assignment; index into the scope-appropriate collection.
8. **Status**: `registered → extracted → chunked → indexed` (+`failed`). Idempotent; re-run creates new extractor versions with `supersedes_id`.

## Jobs
Each stage runs as one durable `ingestion_jobs` row per evidence version. The default enqueue key is derived from stage + version + handler name/version, so repeating a submission returns the same job; an explicit rerun creates a new execution. Retryable failures return to `queued` until `max_attempts`, non-retryable failures become `failed` with a stable error code, and handlers execute inside a savepoint so a failed stage leaves no partial documents/chunks. Timeouts are checked when the handler returns; a parser that can block must enforce `context.remaining_seconds` itself or run in a subprocess.

## HTTP API and baseline EXTRACT handler (ING-014)
User uploads enter through `POST /api/v1/cases/{case_id}/evidence` (multipart `file` + optional `title`), authorized to the case owner with the fail-closed bearer-token map in `API_AUTH_TOKENS` (`yourguilty/api/auth.py`). `yourguilty/api/routes/evidence.py` delegates to `yourguilty/case_intelligence/ingest/service.py`, which provisions a provisional evidence row inside a SAVEPOINT, calls ING-002 `validate_and_store`, updates `kind`/`media_type`/`title` from validated metadata, and enqueues the EXTRACT job; the request session dependency owns commit/rollback. Rejections and duplicate-content conflicts roll the savepoint back (no evidence/version/document/job rows) while rejected bytes remain quarantined; stable rejection codes map to 400/409/413/415/422 problem+json responses. `GET /api/v1/jobs/{job_id}` returns owner-visible safe job fields (`job_id`, `case_id`, `evidence_id`, `evidence_version_id`, `stage`, `status`, `attempts`, `max_attempts`, `last_error_code`, `pipeline_status`, timestamps) and omits `idempotency_key`, `file_uri`, `last_error_detail`, and `result_summary`; missing/foreign resources and unconfigured or invalid credentials share the uniform 404. `IngestionRuntime` in `api/dependencies.py` builds the engine, file/quarantine stores, and runner lazily on first protected request, so health checks open no DB connections and create no storage directories.

The default EXTRACT handler (`DefaultExtractHandler` in `case_intelligence/ingest/handlers.py`, registered by `build_default_job_runner`) persists a `DocumentRow` without committing, letting the job runner own retry and savepoint semantics: PDFs go through `parse_evidence_version`/`PdfTextParser` with configured limits and the job deadline; UTF-8 text/markdown verifies the original's SHA-256 digest and records the parser as `stdlib-utf8-text` v0.1; images fail permanently with `ocr_not_implemented` until ING-005/ING-007; unsupported media fail with `unsupported_media_type`; parser failures use stable `PdfParseError.code` values, retryable parser timeouts map to `JobTimeout`, and original-store corruption/missing originals map to `original_corruption`/`original_missing`. Chunk and index handlers are not yet registered.

## Chunk metadata (Pydantic)
```python
class ChunkMeta(BaseModel):
    case_id: str; document_id: str; evidence_id: str; evidence_version_id: str
    chunk_id: str; chunk_index: int
    media_type: Literal["pdf","image","audio","video","text"]
    source_type: str                     # police_report, witness_statement, cctv, forensic_report...
    locator: Locator                     # {page} | {t_start,t_end} | {frame_ts,bbox?}
    source_kind: Literal["original","derived"]
    extractor: str; extractor_version: str; extractor_confidence: float | None
    timestamps: TimeSet                  # see EVIDENCE_PROVENANCE
    label: AccessLabel                   # non-authoritative hint at query time
    extraction_status: Literal["ok","low_confidence","failed"]
    lang: str | None
    annotations: tuple[str, ...]        # advisory, e.g. ("injection_suspect",)
```
Authoritative access is resolved from `evidence_grants`; `label` is a defensive hint and for propagation.

Implemented in `backend/yourguilty/case_intelligence/schemas.py` with `SCHEMA_VERSION = "1.0"`. `ChunkMeta`, `Citation`, and `RetrievedPassage` are frozen strict models built on the shared domain `Locator`, `TimeSet`, `AccessLabel`, typed identifiers, and enums. `export_json_schemas()` emits a JSON-serializable bundle containing `ChunkMeta`, `Locator`, `Citation`, and `RetrievedPassage` for downstream consumers. Annotation values must be unique/non-empty, confidence stays in `[0, 1]`, citation quotes are non-blank and at most 200 characters, and a `RetrievedPassage` cannot cite a different `evidence_id`.

## Derived observations (ING-009)
OCR, caption, transcript, scene, and entity outputs are persisted as `derived_observations` rows through `case_intelligence/provenance/observations.py` (`create_observation`, `persist_observation`, `load_observation`) and the repository-layer `ObservationRepository`. Persistence accepts `source_labels` and never a caller-supplied `label`: `inherit_observation_label` asks `PermissionService.label_for` for the most restrictive composed label and re-checks it against every source, so the stored label is never wider than its inputs. Each observation's `Provenance` always includes its source evidence version in `inputs` (built by `build_observation_provenance` or normalized on supplied provenance), with extractor identity in `provenance.tool`/`tool_version` and `provenance.model`. The DB-003 schema is unchanged: observation `text` maps to `content`, and locator/provenance/label serialize to the existing JSON columns. Reprocessing the same evidence version passes `supersedes_id` pointing at the prior observation; old rows are retained, only same-version supersession is allowed, self-supersession is rejected, and persistence flushes without committing. `trace_observation_provenance` follows inputs, source versions, supersession, and chunk/document/evidence links to return metadata-only nodes/edges (never observation or chunk text), marking unresolved inputs and reporting depth/node caps via `truncated`.

## Failure modes
Corrupt/encrypted PDF → quarantine; a structurally corrupt PDF that passes the byte-level gate fails the extract job cleanly with status `failed` and a stable error code without partial rows; oversized files are rejected during a bounded read without retention or indexing. OCR low confidence → chunk flagged `low_confidence` (excluded from quote verification unless tolerance); media ffmpeg failure → partial results recorded; malicious PDF instructions → kept verbatim as data with an advisory `injection_suspect` annotation on in-memory `Chunk.annotations` (not yet persisted; downstream prompt layers must still treat all evidence text as untrusted data per INV-10). Hostile-input regressions live in `backend/tests/ingest/test_hostile_inputs.py`.
