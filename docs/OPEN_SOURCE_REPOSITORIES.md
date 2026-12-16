# Open-Source Repositories

Verification method (2026-12-16): LICENSE files fetched from `raw.githubusercontent.com`; repository metadata and latest releases from the GitHub API; package metadata from PyPI and the npm registry; model-weight licenses from the Hugging Face API; install requirements from each project's official documentation. **No repository was cloned and no dependency, model, or dataset was downloaded.** `UNVERIFIED` means the check was not performed or failed; it is not an approval. Versions and licenses can change, so re-check before adoption.

The checked date for every version below is **2026-12-16** unless the cell says otherwise.

## MVP and near-term candidates

| # | Repository | License (VERIFIED) | Latest version (source) | Install / requirements | Windows | Class | Status |
|---|---|---|---|---|---|---|---|
| 1 | [qdrant/qdrant](https://github.com/qdrant/qdrant) | Apache-2.0 | server `v1.20.4` (GitHub release, 2026-12-15); Python client `1.20.1` (PyPI) | Docker image `qdrant/qdrant`, or the native `x86_64-pc-windows-msvc` zip; `pip install qdrant-client`; Python >= 3.10 | Yes (native zip and Docker Desktop) | Runtime service | PROPOSED |
| 2 | [docling-project/docling](https://github.com/docling-project/docling) | MIT (code); default model weights CDLA-Permissive-2.0 / Apache-2.0 | `2.159.0` (PyPI) | `pip install docling`; Python >= 3.10, < 4.0; downloads default models at first use; optional OCR/ASR extras | Yes (x86_64 and arm64) | Python package | UNDER EVALUATION (ADR-020) |
| 3 | [PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Apache-2.0 (code); **pretrained model-weight licenses UNVERIFIED** | `3.8.0` (PyPI) | `pip install paddleocr`; Python >= 3.9; install PaddlePaddle `3.2.0` or another inference engine; model downloads | Yes (CPU/GPU wheels; C++ Windows guide) | Python package | UNDER EVALUATION |
| 4 | [langfuse/langfuse](https://github.com/langfuse/langfuse) | MIT core; `ee/` directories under the Langfuse Enterprise License | server `v4.99.0` (GitHub release, 2026-12-15); Python SDK `5.3.0` (PyPI) | Docker Compose; PostgreSQL, Redis/Valkey, ClickHouse, S3-compatible storage; SDK Python >= 3.11 | Docker Desktop | Runtime service | UNDER EVALUATION |
| 5 | [FFmpeg/FFmpeg](https://github.com/FFmpeg/FFmpeg) | LGPL-2.1+ for most files; optional GPL parts make the build GPL; some files MIT/BSD | `9.1` "Gauss" (ffmpeg.org, 2026-11-20) | System binary or source build; Windows builds from gyan.dev or BtbN | Yes (third-party builds) | CLI tool | PROPOSED (POST_MVP) |
| 6 | [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT (code); model weights MIT for the checked Systran conversions | `1.2.1` (PyPI) | `pip install faster-whisper`; Python >= 3.9; CTranslate2 + PyAV; downloads models | UNVERIFIED | Python package | PROPOSED (POST_MVP) |
| 7 | [networkx/networkx](https://github.com/networkx/networkx) | BSD-3-Clause | `3.7` (PyPI) | `pip install networkx`; Python >= 3.12 (`!=3.14.1`) | Yes (pure Python) | Python package | DEFERRED |
| 8 | [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) | MIT | `0.128.0` (npm) | `npm install -g promptfoo` or `npx promptfoo`; Node 22.22.2+, 24.15+, or 26+ | Yes (Node) | Node CLI | PROPOSED |
| 9 | [confident-ai/deepeval](https://github.com/confident-ai/deepeval) | Apache-2.0 | `4.3.7` (PyPI) | `pip install deepeval`; Python >= 3.10, < 4.0 | Yes (Python) | Python package | OPTIONAL |
| 10 | [vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas) | Apache-2.0 | `0.4.4` (PyPI) | `pip install ragas`; Python >= 3.9 | Yes (Python) | Python package | OPTIONAL |
| 11 | [semgrep/semgrep](https://github.com/semgrep/semgrep) | LGPL-2.1-or-later; registry **rules may carry separate licenses — `UNVERIFIED`** | `1.189.0` (PyPI) | `pipx install semgrep`, `uv tool install semgrep`, or Docker; Python >= 3.10 | Beta (official Windows tab) | CLI | PROPOSED |
| 12 | [alanfrigo/pixel-studio](https://github.com/alanfrigo/pixel-studio) | MIT (not rechecked in this task) | `UNVERIFIED` | Dev tool; outputs committed as assets | `UNVERIFIED` | Dev tool | OPTIONAL |
| 13 | [gitleaks/gitleaks](https://github.com/gitleaks/gitleaks) | MIT | `v8.30.1` (GitHub release, 2026-03-21) | Prebuilt Windows zip, Docker, or package manager | Yes (official zip) | CLI | PROPOSED (CI) |
| 14 | [pyannote/pyannote-audio](https://github.com/pyannote/pyannote-audio) | MIT (code); checked models `speaker-diarization-3.1` and `segmentation-3.0` are MIT | `4.2.0` (PyPI) | `pip install pyannote.audio`; Python >= 3.11; PyTorch; Hugging Face token and acceptance of gated model terms | UNVERIFIED | Python package | OPTIONAL (POST_MVP) |
| 15 | [OpenNyAI/Opennyai](https://github.com/OpenNyAI/Opennyai) | MIT (library); datasets/models licensed separately (see below) | `0.0.15` (PyPI) | `pip install opennyai`; Python >= 3.13 per PyPI metadata; downloads models | UNVERIFIED | Python package | OPTIONAL (research) |

## Additional repositories referenced by the architecture

| Repository | License (VERIFIED) | Latest version (2026-12-16) | Install / notes | Status |
|---|---|---|---|---|
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | MIT | `1.3.3` (PyPI); Python >= 3.11 | `pip install langgraph`; approved orchestration framework | APPROVED |
| [Arize-ai/phoenix](https://github.com/Arize-ai/phoenix) | **Elastic License 2.0** (source-available, not OSI open source) | `23.0.0` (PyPI); Python >= 3.11, < 3.16 | `pip install arize-phoenix` or Docker; internal tracing; not for offering as a managed service | UNDER EVALUATION |
| [pymupdf/PyMuPDF](https://github.com/pymupdf/PyMuPDF) | **AGPL-3.0** or Artifex commercial license | `2.2` (PyPI); Python >= 3.11 | `pip install pymupdf`; network-service use triggers AGPL obligations; commercial license terms `UNVERIFIED` | UNDER EVALUATION (ADR-020) |
| [FlagOpen/FlagEmbedding](https://github.com/FlagOpen/FlagEmbedding) | MIT (code); **BGE-M3 weights MIT**; **BGE Reranker v2-M3 weights Apache-2.0** | `1.4.2` (PyPI) | `pip install FlagEmbedding`; PyTorch + Transformers; downloads weights | PROPOSED |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT | `v1.1.1` (GitHub release, 2026-12-04) | Build from source with CMake; the `v1.1.1` release has no official binary assets | PROPOSED |
| [tesseract-ocr/tesseract](https://github.com/tesseract-ocr/tesseract) | Apache-2.0 | `5.5.5` (GitHub release, 2026-11-26) | System package; Windows installer from UB Mannheim; `tessdata` language files are separate downloads | PROPOSED (MVP OCR) |
| [godotengine/godot](https://github.com/godotengine/godot) | MIT-style (license text begins with the MIT grant) | `4.8-stable` (GitHub release, 2026-12-10) | Engine download; courtroom presentation only | UNDER EVALUATION |
| [dialogic-godot/dialogic](https://github.com/dialogic-godot/dialogic) | MIT | `2.0-alpha-20` (GitHub release, 2026-07-21) | Godot plugin | UNDER EVALUATION |
| [pixijs/pixijs](https://github.com/pixijs/pixijs) | MIT | `8.23.0` (npm) | npm package | UNDER EVALUATION |
| [microsoft/playwright](https://github.com/microsoft/playwright) | Apache-2.0 | `1.66.0` (npm); Node >= 20 | npm package plus browser downloads | PROPOSED |

## Hosted services and data portals (not open-source repositories)

| Source | License / terms | Use | Status |
|---|---|---|---|
| [Kanoon.dev](https://api.kanoon.dev/) | Hosted service; MCP implementation license not published (`UNVERIFIED`); judgment source data is CC-BY-4.0 | Read-only Indian judgment/statute search; free, no API key; 60 requests/minute; logs queries (see `DATASETS_AND_KNOWLEDGE_SOURCES.md`) | OPTIONAL (dev research only) |
| [India Code](https://www.indiacode.gov.in/) | Government portal; **no blanket open license verified**; NIC terms require permission for reproduction; statutory text has a Copyright Act 1957 s.52(1)(q) reproduction exception | Official statute source and citations; bulk ingestion requires legal review | SOURCE UNDER LEGAL REVIEW |
| "Indian Case Law Toolkit" | **UNVERIFIED** — no exact GitHub repository, PyPI package, or npm package found by name on 2026-12-16 | Do not adopt until the exact source URL/package is supplied | UNRESOLVED |

## Commercial-use notes (based on the license text)

- **MIT** (Docling code, faster-whisper, FlagEmbedding, llama.cpp, Promptfoo, OpenNyAI, pyannote.audio, Gitleaks, LangGraph, Pixel Studio): commercial use is permitted; keep the copyright and permission notice in copies or substantial portions.
- **Apache-2.0** (Qdrant, PaddleOCR code, DeepEval, Ragas, Tesseract, BGE Reranker v2-M3, Playwright): commercial use is permitted; keep notices, state changes to modified files, and comply with the patent-termination clause. PaddleOCR **model weights** are not covered by this statement until checked.
- **BSD-3-Clause** (NetworkX): commercial use is permitted with copyright/license retention and no endorsement claims.
- **LGPL-2.1-or-later** (Semgrep; FFmpeg by default): commercial use is permitted, but users must be able to relink/replace the LGPL library; modifications to the LGPL-covered library must be offered under the LGPL. A static build or a GPL-enabled FFmpeg build changes the obligations; verify the exact build flags. Semgrep registry rules may be separately licensed.
- **AGPL-3.0** (PyMuPDF): commercial use is permitted, but providing network interaction with the AGPL-covered code triggers the AGPL source-offer obligation. An Artifex commercial license is the alternative; its terms are `UNVERIFIED`. Prefer a permissive parser unless AGPL is acceptable for the deployment.
- **Elastic License 2.0** (Arize Phoenix): source-available, not OSI open source. Internal use is permitted; the license restricts providing the software as a managed/hosted service and removing notices. Legal review is required before distributing it.
- **Langfuse**: the core is MIT. Files under `ee/` are governed by the Langfuse Enterprise License and require an agreement; do not deploy `ee` features commercially without one.
- **PolyForm Shield 1.0.0** (`Vaquill-AI/open-india-law` code, from 2026-12-15): source-available, not OSI open source. It may not be used to compete with the licensor's stated line of business. Code obtained before 2026-12-15 was Apache-2.0.
- **Open India Law Data License 1.0** (`Vaquill-AI/open-india-law` data, from 2026-12-15): use, copy, and adaptation are permitted for any purpose **except providing a Competing Product**; attribution is required. The licensor's line of business includes legal data products, APIs, bulk datasets, data feeds, search services, and MCP servers.
- **CC-BY-NC / CC-BY-NC-SA 4.0** (ILDC, IL-PCSR): non-commercial research only; attribution required; do not ship the data or commercial derivatives.
- **CC-BY-4.0** (Kanoon.dev source judgments; Open India Law data before 2026-12-15; third-party IndiaCode structured layer): commercial use with attribution. The license of a particular snapshot must be rechecked before use.
- **Indian government statutory text**: the Copyright Act 1957 treats statutes and judgments as government works, but s.52(1)(q)(ii)/(iv) permits reproduction under stated conditions (for an Act, publication together with commentary or other original matter; for a judgment, unless the court prohibits it). This is a statutory exception, not a blanket open-data license.

## Per-repository integration notes

| Repo | Role in YOURGUILTY | Integration notes |
|---|---|---|
| Qdrant | Dense + sparse vector store; payload filters are defense-in-depth only | Docker service or native Windows zip; pin server and client versions. Qdrant starts without authentication/encryption by default: bind to localhost or configure an API key/TLS; never treat payload filters as authorization. |
| Docling | Layout-aware PDF/DOCX parsing candidate behind `DocumentParser` | `pip install docling`; default models are permissively licensed, but optional OCR engines and their models need separate checks. Windows is supported. |
| PaddleOCR | OCR candidate for scans and multilingual text behind `OcrEngine` | Requires PaddlePaddle or another inference engine; Windows CPU/GPU wheels exist. Model-weight licenses must be checked before redistribution. |
| Langfuse | Self-hosted LLM tracing | Heavy stack (Postgres, Redis/Valkey, ClickHouse, S3). MIT core; `ee` features require an Enterprise License. |
| FFmpeg | Audio extraction, keyframes, transcoding | Subprocess wrapper with allow-listed arguments. License depends on build flags; document the chosen Windows build. |
| faster-whisper | Local ASR | CTranslate2/PyAV; model downloads at runtime. Model licenses checked for the Systran conversions; recheck any other checkpoint. |
| NetworkX | In-memory relationship graph (POST_MVP) | Pure Python; Python >= 3.12 for 3.7. |
| Promptfoo | Prompt/regression tests | Node 22.22.2+/24.15+/26+; YAML configs under `tests/prompts/`. |
| DeepEval / Ragas | Optional agent/RAG metrics | Both may call LLM judges, which can add cost; pick one first. |
| Semgrep | Static security scan in CI | Windows support is officially beta; use pipx/uv or Docker. Registry rules can carry separate licenses. |
| Gitleaks | Secret scan in CI | Prebuilt Windows binary; run on staged diffs and full history as appropriate. |
| pyannote.audio | Speaker diarization (POST_MVP) | Gated Hugging Face models require a token and acceptance of terms; checked models are MIT. |
| OpenNyAI | Optional legal NLP research (NER, rhetorical roles, summarization) | Library MIT; datasets and models individually licensed and often gated. Not a source of case evidence and not a runtime dependency. |
| Pixel Studio | Author sprite sheets | Manual dev tool; outputs committed as assets. Version/license not rechecked here. |

## Decisions and open questions

- **Verified and usable for planning:** Qdrant, Docling, PaddleOCR, Langfuse, FFmpeg, faster-whisper, NetworkX, Promptfoo, DeepEval, Ragas, Semgrep, Gitleaks, pyannote.audio, OpenNyAI, LangGraph, Phoenix, PyMuPDF, FlagEmbedding/BGE, llama.cpp, Tesseract, Godot, Dialogic, PixiJS, and Playwright.
- **No new dependency is approved by this task.** Statuses remain `PROPOSED`, `UNDER EVALUATION`, `OPTIONAL`, or `DEFERRED`; adoption happens in the phase task that needs it. ADR-020 remains `UNDER EVALUATION`.
- **Open:** Open India Law's 2026-12-15 relicensing requires review before the POST_MVP legal-corpus task (RAG-018). India Code's bulk-reuse terms need legal review. PaddleOCR model weights are unchecked. The name "Indian Case Law Toolkit" does not resolve to a unique project. Pixel Studio and some optional presentation dependencies were not rechecked.
- **No datasets or model weights were downloaded** during this audit.

Never fabricate endpoints or capabilities: consult each project's own docs during the task that adopts it.
