# Open-Source Repositories

Verification method (2026-12-12): LICENSE files fetched from `raw.githubusercontent.com` (HEAD branch) and, for 3 repos, the GitHub API (`license`, `archived`, `pushed_at`). **Dependencies, install requirements and commercial-use details beyond the license text are `UNVERIFIED`** unless stated; confirm in TASK-AUD-003 before adoption. Licenses of transitive dependencies and bundled model weights are separate and unchecked.

| # | Repository | License (VERIFIED) | Class | Status |
|---|---|---|---|---|
| 1 | [qdrant/qdrant](https://github.com/qdrant/qdrant) | Apache-2.0 | Runtime service | PROPOSED |
| 2 | [docling-project/docling](https://github.com/docling-project/docling) | MIT | Python package | UNDER EVALUATION |
| 3 | [PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Apache-2.0 | Python package | UNDER EVALUATION |
| 4 | [langfuse/langfuse](https://github.com/langfuse/langfuse) | Mixed: LICENSE says portions are licensed differently; MIT for most, separate terms for enterprise portions (`ee` dirs) — read file before use | Runtime service | UNDER EVALUATION |
| 5 | [FFmpeg/FFmpeg](https://github.com/FFmpeg/FFmpeg) | LGPL-2.1+ for most files; some parts GPL when enabled (build-dependent) | CLI tool | PROPOSED |
| 6 | [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | Python package | PROPOSED (POST_MVP) |
| 7 | [networkx/networkx](https://github.com/networkx/networkx) | BSD-3-Clause | Python package | DEFERRED |
| 8 | [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) | MIT (copyright notice + MIT grant text) | Node CLI | PROPOSED |
| 9 | [confident-ai/deepeval](https://github.com/confident-ai/deepeval) | Apache-2.0 | Python package | OPTIONAL |
| 10 | [vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas) | Apache-2.0 | Python package | OPTIONAL |
| 11 | [semgrep/semgrep](https://github.com/semgrep/semgrep) | LGPL-2.1 (API: not archived; last push 2026-12-11). Registry **rules** may carry separate licenses — `UNVERIFIED` | CLI | PROPOSED |
| 12 | [alanfrigo/pixel-studio](https://github.com/alanfrigo/pixel-studio) | MIT | Dev tool | OPTIONAL |

## Additional repositories referenced by the architecture
| Repository | License (VERIFIED) | Class | Note |
|---|---|---|---|
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | MIT | Python package | APPROVED framework |
| [Arize-ai/phoenix](https://github.com/Arize-ai/phoenix) | **Elastic License 2.0** (source-available, not OSI open source; restricts offering as hosted service) | Runtime service | UNDER EVALUATION — prefer Langfuse unless ELv2 acceptable |
| [pymupdf/PyMuPDF](https://github.com/pymupdf/PyMuPDF) | **AGPL-3.0** (API) | Python package | UNDER EVALUATION — network-service use triggers AGPL obligations; commercial license exists (terms `UNVERIFIED`) |
| [FlagOpen/FlagEmbedding](https://github.com/FlagOpen/FlagEmbedding) | MIT (code). **BGE-M3 / reranker model-weight licenses: UNVERIFIED** | Python package | PROPOSED |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT | Runtime process | PROPOSED |
| [tesseract-ocr/tesseract](https://github.com/tesseract-ocr/tesseract) | Apache-2.0 | CLI | PROPOSED |
| [godotengine/godot](https://github.com/godotengine/godot) | MIT-style (license text begins with the MIT grant) | Engine | UNDER EVALUATION |
| [dialogic-godot/dialogic](https://github.com/dialogic-godot/dialogic) | MIT | Godot plugin | UNDER EVALUATION |
| [pixijs/pixijs](https://github.com/pixijs/pixijs) | MIT (API) | npm package | UNDER EVALUATION |

## Per-repository integration notes
| Repo | Role in YOURGUILTY | Integration | Install requirement |
|---|---|---|---|
| Qdrant | Dense + sparse vector store, payload filters (defense-in-depth only) | Docker service; Python client | Docker; version pin `UNVERIFIED` |
| Docling | Layout-aware PDF/DOCX parsing candidate | Python package behind `DocumentParser` interface | `UNVERIFIED` (model downloads, size) |
| PaddleOCR | OCR candidate for scans/multilingual | Behind `OcrEngine` interface | `UNVERIFIED` (Paddle framework, GPU optional) |
| Langfuse | LLM tracing (self-hosted) | Harness trace exporter | Docker stack; components `UNVERIFIED` |
| FFmpeg | Audio extraction, keyframes, transcoding | Subprocess wrapper with allow-listed args | System binary |
| faster-whisper | Local ASR | Python; models downloaded at runtime | CPU/GPU; model sizes `UNVERIFIED` |
| NetworkX | In-memory relationship graph (later) | Built from case graph tables per principal | pure Python |
| Promptfoo | Prompt/regression tests | YAML configs in `tests/prompts/` | Node |
| DeepEval/Ragas | Agent/RAG metrics | Optional eval scripts | Python; may require LLM judge calls (cost) |
| Semgrep | Static security scan | CI step | CLI |
| Pixel Studio | Author sprite sheets | Manual dev tool; outputs committed as assets | `UNVERIFIED` |

Never fabricate endpoints or capabilities: consult each project's own docs during the task that adopts it.
