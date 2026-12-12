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
3. **Extract** per modality (MULTIMODAL_PROCESSING.md).
4. **Normalize**: Unicode normalize, de-hyphenate, strip headers/footers heuristics, preserve page numbers.
5. **Chunk**: structure-aware chunks (paragraph/section; statements split by speaker/question-answer turns); target size and overlap configurable (`UNVERIFIED` best values — tune in TASK-ING-005); each chunk keeps `locator` and neighbors for context assembly.
6. **Metadata**: see schema; `label` initially = evidence label (owner scope).
7. **Embed/index**: only after label assignment; index into the scope-appropriate collection.
8. **Status**: `registered → extracted → chunked → indexed` (+`failed`). Idempotent; re-run creates new extractor versions with `supersedes_id`.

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
```
Authoritative access is resolved from `evidence_grants`; `label` is a defensive hint and for propagation.

## Failure modes
Corrupt/encrypted PDF → quarantine; OCR low confidence → chunk flagged `low_confidence` (excluded from quote verification unless tolerance); media ffmpeg failure → partial results recorded; malicious PDF instructions → treated as data with injection-flag annotation.
