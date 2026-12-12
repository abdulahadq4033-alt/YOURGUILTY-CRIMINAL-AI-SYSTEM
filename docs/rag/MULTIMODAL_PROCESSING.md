# Multimodal Processing

Do not assume one model handles all modalities. Each stage is an interface with swappable engines. MVP: PDF, text, images. POST_MVP: audio, video.

## PDFs
Text layer first (PyMuPDF if ADR-020 permits, else Docling/alt). Pages with little or no text → OCR (Tesseract MVP; PaddleOCR evaluated). Per-page records: text, OCR flag, confidence, page image reference. Tables via Docling `UNDER EVALUATION`. Locator = page (+bbox optional).

## Images
OCR (text), caption/scene description via a vision model (capability-checked provider or local VLM), EXIF extraction (timestamps, device) kept as separate metadata, original reference. Output observations are **derived** with extractor confidence.

## Audio
faster-whisper transcription with word/segment timestamps; optional speaker diarization (OPTIONAL/RESEARCH; library choice `UNVERIFIED` — requires evaluation, possible gated models); chunks = speaker-turn or ≤30-s segments with `t_start/t_end`; language detection; confidence from ASR (logprob heuristics).

## Video
1. FFmpeg: extract audio → audio pipeline. 2. Scene/keyframe selection: scene-change detection plus fixed-interval fallback; **not every frame**. 3. Per keyframe: OCR (on-screen text such as clocks) and vision caption. 4. Build timestamped scene segments `[t_start,t_end]` with observations and linked keyframe images. 5. Clock handling: displayed timestamp (burned-in OCR) vs recording metadata kept separately; offset hypotheses with provenance.

## Derived observation record
```python
class Observation(BaseModel):
    observation_id: str; evidence_id: str; evidence_version_id: str
    locator: Locator; text: str
    kind: Literal["ocr","caption","transcript","scene","entity"]
    extractor: str; extractor_version: str; confidence: float | None   # extractor confidence, not truth
    keyframe_ref: str | None; supersedes_id: str | None
```
Rules: observations never replace the original; low-confidence observations are marked and weighted lower; agents are told which items are derived.

## Missing-step checklist (must exist before declaring a modality done)
hash/dedup · corrupt-file handling · language handling · confidence capture · time-metadata capture · deterministic ffmpeg arguments · resource limits · idempotent reprocessing · test fixtures.

## Hardware note
Local ASR + VLM + LLM + embeddings may exceed a limited-VRAM machine; run ingestion jobs sequentially and unload models between jobs (TASK-AUD-002 records the baseline).
