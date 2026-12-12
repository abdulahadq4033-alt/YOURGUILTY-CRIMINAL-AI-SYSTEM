# RAG Component Migration

Status: PROPOSED plan; concrete mappings blocked until the audit.

## Target modules (YOURGUILTY)
```
case_intelligence/
  ingest/        # parsers, OCR, normalize, chunk, hash, jobs      <- A candidates
  embed/         # EmbeddingService interface (+BGE-M3 impl)         <- B (adapt wrapper)
  index/         # QdrantIndex, SparseIndex, scope manager           <- new (+B Chroma adapter if kept)
  retrieve/      # planner, hybrid, rrf, rerank, claim, temporal     <- B/new
  context/       # assembly, citations, quote verification           <- B/new
  provenance/    # locators, time model, derived observations        <- new
```
Permission code lives in `permissions/`, not in `case_intelligence/`; `case_intelligence` calls it through an injected interface.

## Interfaces to define first (TASK-EMR-010)
`DocumentParser.parse(file) -> ParsedDocument`, `OcrEngine.ocr(image) -> OcrResult`, `Chunker.chunk(parsed, policy) -> list[Chunk]`, `EmbeddingService.embed(texts) -> vectors`, `VectorIndex.upsert/search(scope, filter)`, `LexicalIndex`, `Reranker.rerank`, `ContextAssembler`, `CitationVerifier`.

## Migration rules
1. Copy into the new package with attribution comments and license check; run the original tests adapted to the new interface.
2. Remove medical vocabulary, defaults, prompts and schema fields.
3. Replace global singletons with injected dependencies (needed for per-principal scoping).
4. Add: locators (page/timestamp), label propagation, scope-aware indexing, quote verification.
5. Add YOURGUILTY tests: permission-leak canaries, golden-case retrieval metrics.
6. Keep an `EMR_ORIGIN.md` in each migrated module listing source files (paths/commits) after audit.
7. Do not copy datasets, models, DB dumps or credentials.

## Risks
Hidden single-tenant assumptions (global Chroma collection, global caches); medical-tuned chunking; license of dependencies; embeddings dimension change (re-index required); behavior regression when swapping Chroma→Qdrant.
