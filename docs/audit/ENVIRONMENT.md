# Development Environment & Hardware Baseline (`TASK-AUD-002`)

Audit date: **2026-12-16** (local time, UTC+05:00)
Repository: `main` @ `6902280` (`docs(audit): verify repository licenses, versions and install needs (AUD-003)`)
Method: read-only probes from PowerShell on the development laptop. **No dependency, model weight, or dataset was installed or downloaded; the EMR repository was not touched.** Values are reported exactly as measured, with the command used. `MISSING` means the executable was not found on `PATH`; `UNVERIFIED` means the check could not be performed and the reason is stated.

This report supersedes the historical `docs/audit/yg_audit_pack/ENVIRONMENT.md` scaffold, which remains as a handoff artefact.

---

## 1. Machine baseline

| Item | Measured value | Command |
|---|---|---|
| OS | Windows 11 Home Single Language, `10.0.26300`, build `26300`, AMD64 | `Get-CimInstance Win32_OperatingSystem` |
| CPU | AMD Ryzen 5 7535HS with Radeon Graphics | `Get-CimInstance Win32_Processor` |
| CPU cores / threads | 6 cores / 12 logical processors | `Win32_Processor.NumberOfCores/NumberOfLogicalProcessors` |
| RAM total | **15.32 GiB** (16,067,364 KB) | `Win32_OperatingSystem.TotalVisibleMemorySize` |
| RAM available (sampled) | **0.72 GiB** (759,532 KB) | `Win32_OperatingSystem.FreePhysicalMemory` |
| Commit limit / available commit | **43.63 GiB / 0.90 GiB** | `Win32_OperatingSystem.TotalVirtualMemorySize/FreeVirtualMemory` |
| Page file | `C:\pagefile.sys`, 28,984 MB allocated, 3,639 MB in use | `Get-CimInstance Win32_PageFileUsage` |
| Working-set sum of all processes | 8.1 GiB | `Measure-Object -InputObject (Get-Process) -Property WorkingSet64 -Sum` |
| Non-paged / paged pool | 2.2 GiB / 1.3 GiB | `Get-Counter '\Memory\Pool * Bytes'` |
| Disk `C:` | **447.4 GB total, 40.4 GB free** | `Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3"` |
| GPU (discrete) | **NVIDIA GeForce RTX 3050 Laptop GPU, 4,096 MiB VRAM** | `nvidia-smi --query-gpu=...` |
| GPU VRAM free (sampled) | 3,961 MiB; 2 MiB used; 0% utilisation; 67 °C idle | `nvidia-smi --query-gpu=...` |
| NVIDIA driver / CUDA runtime | Driver `610.91`, CUDA UMD `13.3` | `nvidia-smi` header |
| CUDA toolkit (`nvcc`) | **MISSING** | `Get-Command nvcc` |
| GPU (integrated) | AMD Radeon(TM) Graphics, 512 MiB reported shared adapter RAM | `Win32_VideoController` |

### Memory-pressure finding

At sample time the machine had **0.72 GiB physical RAM free and 0.90 GiB commit free**, while the sum of process working sets was only 8.1 GiB and the page file was 28.3 GiB. This means a large amount of commit charge is held outside visible process working sets (driver/kernel reservations, Hyper-V/WSL, or a leak) — the exact owner is **UNVERIFIED**. Practically:

- Any CPU model load will spill heavily to the page file and run slowly until the machine is restarted or background applications are closed.
- Benchmarks in this report are intentionally **not** taken under this pressure; a clean boot is required before measuring BGE-M3 load time or throughput.
- This is an observation, not a diagnosed fault; no repair was attempted.

---

## 2. Toolchain

| Component | Measured version | Status | Notes |
|---|---|---|---|
| `git` | `2.55.0.windows.5` | OK | |
| `uv` | `0.11.33` (2026-07-28, x86_64-pc-windows-msvc) | OK | |
| Python (project venv) | **CPython 3.12.13** at `backend/.venv/Scripts/python.exe` | OK | Satisfies `requires-python >=3.12,<3.13` |
| `pip` (inside venv) | present via venv | OK | Bare `python`/`pip` WindowsApps stubs still fail; always use `backend/.venv` or `uv` |
| `pytest` | `9.2.0` | OK | In `backend/.venv` |
| `ruff` | `0.17.7` | OK | In `backend/.venv` |
| `import-linter` | `2.17` | OK | In `backend/.venv` |
| `node` | `v25.6.1` | OK with caveat | Odd-numbered, non-LTS line; see Promptfoo note |
| `npm` | `11.9.0` | OK | |
| `pnpm` | `12.4.2` | OK | |
| `npx` | present | OK | |
| `docker` CLI | `29.6.2`, build `dfc4efb` | OK | |
| Docker daemon | **running**, Docker Desktop, `x86_64`, 12 CPUs, **7.419 GiB** VM memory | OK | Previous AUD-001 sandbox block is resolved |
| `ollama` | `0.40.22`; service reachable; 3 models installed | OK | See §3 |
| `rg` | `C:\Users\Abdul Ahad Q\.pi\agent\bin\rg.exe` | OK | Non-standard location but on `PATH` |
| `ffmpeg` | — | **MISSING** | Phase 03 POST_MVP; install a verified LGPL/GPL build |
| `tesseract` | — | **MISSING** | Phase 03 MVP OCR; install engine + `tessdata` |
| `psql` | — | **MISSING** | Use `docker exec yourguilty-postgres psql` |
| `semgrep` | — | **MISSING** | Phase 01 CI (optional locally) |
| `promptfoo` | — | **MISSING** | Phase 13; Node requirement below |
| `playwright` (global CLI) | — | **MISSING** | Phase 11 will add it as a project dependency |
| `llama-server` | — | **MISSING** | Phase 06; build from source |
| Qdrant binary | — | **MISSING** | Server runs in Docker |
| `nvcc` (CUDA toolkit) | — | **MISSING** | Not required: a prebuilt PyTorch wheel brings its own runtime |

### Node compatibility warning

Promptfoo `0.128.0` declares Node `^22.22.2 || ^24.15.0 || >=26`. The installed **Node `25.6.1` does not satisfy that range**. Playwright requires Node >= 20 and is unaffected. Before Phase 13, either switch to Node 22/24 LTS with a version manager or run Promptfoo in a pinned container. No Node change was made by this audit.

### Python model stack

`torch`, `FlagEmbedding`, `sentence-transformers`, `transformers`, `qdrant-client`, and `onnxruntime` are **not installed** in `backend/.venv`. The Hugging Face cache contains only `sentence-transformers/all-MiniLM-L6-v2` and `cross-encoder/ms-marco-MiniLM-L-6-v2`; **BGE-M3 and BGE Reranker v2-M3 weights are absent**.

---

## 3. Running services

| Service | Version | Endpoint | State |
|---|---|---|---|
| `yourguilty-postgres` | PostgreSQL **16.16** (`postgres:16-alpine`) | `127.0.0.1:5434` | Up, healthy |
| `yourguilty-qdrant` | Qdrant **1.20.3** (`qdrant/qdrant:v1.20.3`) | `127.0.0.1:6333-6334` | Up, healthy; `GET /healthz` = 200 |
| Ollama | `0.40.22` | `127.0.0.1:11434` | Up; no model loaded (`ollama ps` empty) |
| Docker Desktop VM | 29.6.2 | — | 12 CPUs, 7.419 GiB RAM, 16 containers running |

Ollama models installed (sizes reported by `ollama list`):

| Model | Size | Fits 4 GB VRAM? |
|---|---|---|
| `medgemma2:e4b-q4_K_M` | 6.6 GB | No — CPU/partial offload only |
| `qwen3:8b` | 5.2 GB | No — CPU/partial offload only |
| `qwen2.5-coder:7b-instruct` | 4.7 GB | No — CPU/partial offload only |

Non-YOURGUILTY containers are also running: four `emr-*` containers (`emr-postgres` 17, `emr-redis` 7, `emr-chroma` 1.5.9, `emr-minio`) and ten `supabase_*_ProjectCollab` containers (one, `supabase_vector`, is restarting). They consume RAM and ports. **The EMR source path was not inspected in this task**; `TASK-EMR-001` remains `NOT_STARTED` pending the owner-provided repository path and is not unblocked by this report.

Qdrant note: the running server is `1.20.3`, one patch behind the `1.20.4` latest release recorded in `OPEN_SOURCE_REPOSITORIES.md`. That is an environment pin, not a documentation error; pin the Python client to the same minor line when RAG-003 adds it.

---

## 4. Model memory requirements

Model-card checks (2026-12-16): neither card publishes a memory requirement. The figures below are **derived from verified parameter counts and weight-file sizes**, with the arithmetic shown. Activation and runtime overheads are labelled **ESTIMATE**; they are not measured.

| Model | Verified parameters | Verified weight file | fp32 weights | fp16 weights | Card limits |
|---|---|---|---|---|---|
| `BAAI/bge-m3` | 568M (card; XLM-RoBERTa-large backbone) | `pytorch_model.bin` **2,271,145,830 bytes = 2.12 GiB** (2.27 GB) | 2.12 GiB | ~1.06 GiB | 8192 tokens, 1024-d |
| `BAAI/bge-reranker-v2-m3` | **567,755,777** F32 (safetensors metadata) | `model.safetensors` **2,271,071,852 bytes = 2.12 GiB** | 2.12 GiB | ~1.06 GiB | pair inputs; card examples truncate at 512 tokens |

Arithmetic: fp32 = parameters × 4 bytes; fp16 = parameters × 2 bytes. Example: `567,755,777 × 4 = 2,271,023,108` bytes, matching the published file size.

### Estimated peak memory (ESTIMATE — not measured)

| Scenario | Peak RAM / VRAM estimate | Basis |
|---|---|---|
| BGE-M3, CPU, fp32, batch 8 × 512 tokens | **4–6 GiB RAM** | 2.12 GiB weights + 0.3–0.8 GiB PyTorch runtime + activations |
| BGE-M3, CPU, fp32, batch 1 × 8192 tokens | **6–10 GiB RAM** | Long-sequence attention/activation growth; implementation-dependent (SDPA vs eager) |
| BGE-M3, GPU, fp16, batch 8 × 512 tokens | **2.5–3.5 GiB VRAM** | 1.06 GiB weights + CUDA context + activations |
| BGE-M3, GPU, fp16, 8192 tokens | **> 4 GiB VRAM (likely OOM)** | Attention buffers at 8192 tokens on a 4 GiB card |
| BGE Reranker v2-M3, CPU, fp32, 20 × 512-token pairs | **3–5 GiB RAM** | 2.12 GiB weights + runtime + small pair activations |
| BGE Reranker v2-M3, GPU, fp16, 20 × 512-token pairs | **2–3 GiB VRAM** | 1.06 GiB weights + CUDA context + pair activations |
| BGE-M3 + reranker loaded concurrently, GPU fp16 | **> 4 GiB VRAM** | 2.12 GiB weights alone + two CUDA contexts + activations |

### Measured load: UNVERIFIED

Loading the two models was **not performed**. Reason: `torch` and `FlagEmbedding` are not installed, the weights are not cached, and installing the model stack plus downloading ~2.3 GB per model violates this task's "do not install large dependencies" constraint. Load time and true peak RAM/VRAM therefore remain **UNVERIFIED**. The commands below reproduce the measurement when the Phase 04 task installs the stack.

---

## 5. Go / no-go by component

| Component | Requirement | Available on this machine | Verdict |
|---|---|---|---|
| Python backend (FastAPI/Pydantic/SQLAlchemy) | CPython 3.12.x | 3.12.13 | **GO** |
| PostgreSQL | Docker service | 16.16 on `127.0.0.1:5434` | **GO** |
| Qdrant server | Docker service | 1.20.3 on `127.0.0.1:6333` | **GO** (pin client 1.20.x) |
| Qdrant Python client | `qdrant-client` | not installed | **PENDING** Phase 04 |
| BGE-M3 embeddings, CPU fp32 @512 tokens | ~4–6 GiB free RAM | 0.72 GiB free / 0.90 GiB commit | **CONDITIONAL** — free memory first; page file makes it slow |
| BGE-M3 embeddings, GPU fp16 @≤512 tokens | ~2.5–3.5 GiB VRAM | 3.96 GiB free | **CONDITIONAL GO** — cap batch and sequence length |
| BGE-M3 embeddings, GPU @8192 tokens | >4 GiB VRAM | 4 GiB total | **NO-GO** (estimate) — chunk or use CPU |
| BGE Reranker v2-M3, GPU fp16 @512 pairs | ~2–3 GiB VRAM | 3.96 GiB free | **GO** after the embedder is unloaded |
| BGE Reranker v2-M3, CPU fp32 | ~3–5 GiB free RAM | 0.72 GiB free | **CONDITIONAL** — free memory first |
| Embedder + reranker resident together on GPU | >4 GiB VRAM | 4 GiB total | **NO-GO** — load sequentially |
| Local LLM `qwen3:8b` / `qwen2.5-coder:7b` (Q4) | ≤4 GiB VRAM for full GPU | 4.7–5.2 GB model size | **NO-GO full GPU; partial offload only** |
| Local LLM `medgemma2:e4b` (Q4) | ≤4 GiB VRAM | 6.6 GB model size | **NO-GO full GPU; partial/CPU only** |
| Ollama runtime | Service | 0.40.22, running | **GO** |
| Docker Desktop | Daemon | 29.6.2, running, 7.419 GiB VM | **GO** (limits container RAM) |
| FFmpeg | CLI | MISSING | **PENDING** Phase 03 POST_MVP |
| Tesseract | CLI + `tessdata` | MISSING | **PENDING** Phase 03 MVP OCR |
| llama.cpp `llama-server` | Runtime | MISSING | **PENDING** Phase 06; build from source |
| Node tooling for Promptfoo | Node 22/24 LTS or ≥26 | 25.6.1 | **NO-GO as installed** — switch Node or containerise |
| Disk | Working space | 40.4 GB free | **GO for now** — multi-GB weights/datasets will consume it; monitor |

---

## 6. Recommendation: sequential, not concurrent

**Load models sequentially on this machine.** With 4,096 MiB of VRAM, the embedder and reranker cannot safely co-reside: their fp16 weights alone total ~2.12 GiB, and two CUDA contexts plus activations push peak use past the card's capacity. Recommended order per retrieval batch:

1. Load **BGE-M3 on GPU with `use_fp16=True`**, `max_length` 512 (1024 maximum for short legal passages), batch sized to stay under ~3.5 GiB.
2. Encode and write vectors; then drop the model, `gc.collect()`, and `torch.cuda.empty_cache()`.
3. Rerank on **CPU** (20–50 pairs × 512 tokens is cheap and avoids another GPU load), or reload the reranker on GPU in fp16 if latency demands it.
4. Never run embedder and reranker in the same process on the GPU concurrently. If a long-lived service must serve both, put the reranker on CPU and reserve the GPU for embeddings.

Additional operating rules:

- **Free memory before CPU inference.** 0.72 GiB free RAM is not enough for a 2.12 GiB weight load without paging. Close Docker Desktop, WSL, browsers, and the IDE, or reboot, before benchmarking or running CPU inference.
- **Do not send 8192-token inputs to the 4 GiB GPU.** Chunk documents to ≤1024 tokens for embedding, or run long inputs on CPU.
- **Keep the Docker VM budget in mind.** Docker Desktop is capped at 7.419 GiB; PostgreSQL and Qdrant currently use ~100 MiB together, leaving room, but large Qdrant collections and the `emr-*`/`supabase_*` stacks compete for the same host RAM.
- **Local LLMs are CPU-first on this machine.** Any 7B–8B Q4 model exceeds VRAM; expect partial offload and low tokens/second. For development, prefer a 3B–4B Q4 model or a hosted provider, and record actual throughput in `TASK-AUD-007`.
- **Promptfoo needs a supported Node.** Use Node 22/24 LTS before Phase 13.

---

## 7. Reproducible command list

PowerShell, run from the repository root unless noted. These are the exact probes used; none installs or downloads anything.

```powershell
# OS, CPU, RAM, GPU, disk
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,TotalVisibleMemorySize,FreePhysicalMemory,TotalVirtualMemorySize,FreeVirtualMemory
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,AdapterRAM,VideoModeDescription
Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select-Object DeviceID,Size,FreeSpace
Get-CimInstance Win32_PageFileUsage | Select-Object Name,AllocatedBaseSize,CurrentUsage
Get-Counter '\Memory\Available MBytes','\Memory\Committed Bytes','\Memory\Commit Limit','\Memory\Pool Nonpaged Bytes','\Memory\Pool Paged Bytes'
(Get-Process | Measure-Object WorkingSet64 -Sum).Sum

# GPU
nvidia-smi
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,utilization.gpu,temperature.gpu --format=csv
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv

# Toolchain
git --version
uv --version
backend\.venv\Scripts\python.exe --version
backend\.venv\Scripts\python.exe -m pytest --version
backend\.venv\Scripts\ruff.exe --version
backend\.venv\Scripts\lint-imports.exe --version
node --version
npm --version
pnpm --version
docker --version
docker info --format '{{.ServerVersion}}|{{.OperatingSystem}}|{{.Architecture}}|{{.NCPU}}|{{.MemTotal}}'
ollama --version
ollama list
ollama ps
foreach ($t in @('ffmpeg','tesseract','psql','semgrep','promptfoo','playwright','nvcc','llama-server')) { Get-Command $t -ErrorAction SilentlyContinue }

# Services
docker ps --format '{{.Names}}|{{.Image}}|{{.Status}}|{{.Ports}}'
docker exec yourguilty-postgres postgres --version
(Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:6333/ -TimeoutSec 5).Content
(Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:6333/healthz -TimeoutSec 5).StatusCode

# Python model stack presence (no import/download)
backend\.venv\Scripts\python.exe -c "import importlib.util as u; print({m: u.find_spec(m) is not None for m in ['torch','FlagEmbedding','sentence_transformers','transformers','qdrant_client','onnxruntime']})"
Get-ChildItem "$env:USERPROFILE\.cache\huggingface\hub" -Directory | Select-Object -ExpandProperty Name
```

Deferred model-load measurement (run in Phase 04, after installing `FlagEmbedding`/`torch` and accepting that weights download). Run once on a clean boot, with `nvidia-smi --query-gpu=memory.used --format=csv -l 1` sampling VRAM in a second terminal:

```powershell
# CPU fp32, 512 tokens
backend\.venv\Scripts\python.exe -c "import time,os,psutil; from FlagEmbedding import BGEM3FlagModel; p=psutil.Process(os.getpid()); m=BGEM3FlagModel('BAAI/bge-m3', use_fp16=False); t=time.time(); m.encode(['legal test passage '*40]*8, max_length=512, batch_size=8); print('seconds', round(time.time()-t,2), 'peak_rss_gib', round(p.memory_info().peak_wset/2**30,2))"

# GPU fp16, 512 tokens (watch nvidia-smi in another shell)
backend\.venv\Scripts\python.exe -c "import time; from FlagEmbedding import BGEM3FlagModel; m=BGEM3FlagModel('BAAI/bge-m3', use_fp16=True); t=time.time(); m.encode(['legal test passage '*40]*8, max_length=512, batch_size=8); print('seconds', round(time.time()-t,2))"

# Reranker, GPU fp16, 20 pairs x 512 tokens
backend\.venv\Scripts\python.exe -c "import time; from FlagEmbedding import FlagReranker; r=FlagReranker('BAAI/bge-reranker-v2-m3', use_fp16=True); pairs=[('query','passage '*80)]*20; t=time.time(); r.compute_score(pairs, max_length=512); print('seconds', round(time.time()-t,2))"
```

`psutil` is not installed; install it only in the throwaway measurement environment or replace `peak_wset` with a PowerShell `Get-Process` sample loop.

---

## 8. Documentation updates

No changes were required in `docs/OPEN_SOURCE_REPOSITORIES.md`, `docs/DATASETS_AND_KNOWLEDGE_SOURCES.md`, or `docs/integration/EMR_COMPONENT_AUDIT.md`:

- `OPEN_SOURCE_REPOSITORIES.md` records **latest upstream** versions (`qdrant/qdrant` `1.20.4`); the locally pinned `1.20.3` is an environment fact, not a documentation error. Windows-support cells remain unchanged because no new Windows install was attempted.
- `DATASETS_AND_KNOWLEDGE_SOURCES.md` still correctly states that no dataset was downloaded.
- `EMR_COMPONENT_AUDIT.md` still correctly reports `BLOCKED — awaiting EMR repository path`; the presence of running `emr-*` containers does not supply the source path, and this task did not inspect the EMR project.

---

## 9. Open issues

1. **Memory pressure is unresolved.** 0.72 GiB free RAM / 0.90 GiB free commit with only 8.1 GiB of visible working sets. The consumer is **UNVERIFIED**; reboot and re-measure before model benchmarks. If it persists on a clean boot, investigate drivers and Hyper-V/WSL reservations.
2. **Measured BGE memory/load time is UNVERIFIED** by design (no large installs). The deferred commands in §7 close this in Phase 04.
3. **Node 25.6.1 is outside Promptfoo's supported engine range.** Resolve before Phase 13; no change made now.
4. **The 4 GiB GPU cannot host a 7B–8B Q4 LLM or both retrieval models at once.** Plan for sequential loading and CPU/partial offload; confirm real throughput in `TASK-AUD-007`.
5. **Disk headroom is 40.4 GB.** Adequate for the repository and a few models, but not for the full Open India Law corpus or many checkpoints.
6. **EMR containers are running but the source path is still unknown.** `TASK-EMR-001` is not unblocked by this audit; do not infer the repository from container names alone.
