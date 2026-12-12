# Master Task Tracker

All tasks start `NOT_STARTED`. Statuses: NOT_STARTED, IN_PROGRESS, BLOCKED, IN_REVIEW, COMPLETED, DEFERRED. Update only after verification (see AGY_WORKFLOW.md). Scope: MVP / POST_MVP / OPTIONAL / RESEARCH. Tasks marked *EMR source needed* cannot start until the EMR repository path is provided.

## Milestone progress

| Phase | Tasks | Completed | MVP tasks | Blocked |
|---|---|---|---|---|
| 00 repository-audit | 18 | 0 | 16 | 0 |
| 01 foundation | 7 | 0 | 7 | 0 |
| 02 database | 13 | 0 | 12 | 0 |
| 03 evidence-ingestion | 15 | 0 | 11 | 0 |
| 04 rag | 24 | 0 | 21 | 0 |
| 05 truth-engine | 17 | 0 | 15 | 0 |
| 06 agent-harness | 14 | 0 | 13 | 0 |
| 07 governance | 12 | 0 | 12 | 0 |
| 08 orchestration | 12 | 0 | 12 | 0 |
| 09 specialist-agents | 10 | 0 | 10 | 0 |
| 10 trial-integration | 8 | 0 | 7 | 0 |
| 11 frontend | 11 | 0 | 10 | 0 |
| 12 courtroom-presentation | 12 | 0 | 9 | 0 |
| 13 testing-and-hardening | 13 | 0 | 11 | 0 |

**Blocked tasks:** none recorded yet (EMR-001..015 will become BLOCKED if the repo path is missing).


## Phase 00 — Repository Audit

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-AUD-001](phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md) | Inventory repository and development tooling | HIGH | MVP | SMALL | — | NOT_STARTED |
| [TASK-AUD-002](phase-00-repository-audit/TASK-AUD-002-verify-hardware-and-toolchain-baseline.md) | Verify hardware and toolchain baseline | HIGH | MVP | SMALL | AUD-001 | NOT_STARTED |
| [TASK-AUD-003](phase-00-repository-audit/TASK-AUD-003-verify-licenses-versions-and-install-needs-of-listed-reposit.md) | Verify licenses, versions and install needs of listed repositories | HIGH | MVP | MEDIUM | AUD-001 | NOT_STARTED |
| [TASK-AUD-004](phase-00-repository-audit/TASK-AUD-004-verify-dataset-access-and-schemas-no-bulk-download.md) | Verify dataset access and schemas (no bulk download) | MEDIUM | RESEARCH | MEDIUM | AUD-001 | NOT_STARTED |
| [TASK-AUD-005](phase-00-repository-audit/TASK-AUD-005-resolve-the-kaggle-notebook-s-real-data-sources.md) | Resolve the Kaggle notebook's real data sources | LOW | RESEARCH | SMALL | AUD-001 | NOT_STARTED |
| [TASK-AUD-006](phase-00-repository-audit/TASK-AUD-006-dry-run-agy-workflow-on-the-documentation.md) | Dry-run AGY workflow on the documentation | HIGH | MVP | SMALL | AUD-001 | NOT_STARTED |
| [TASK-AUD-007](phase-00-repository-audit/TASK-AUD-007-probe-model-provider-capabilities.md) | Probe model provider capabilities | HIGH | MVP | MEDIUM | AUD-002 | NOT_STARTED |
| [TASK-AUD-008](phase-00-repository-audit/TASK-AUD-008-resolve-blocking-open-decisions-for-the-mvp.md) | Resolve blocking open decisions for the MVP | HIGH | MVP | SMALL | AUD-003, AUD-002 | NOT_STARTED |
| [TASK-EMR-001](phase-00-repository-audit/TASK-EMR-001-locate-and-inspect-the-emr-repository.md) | Locate and inspect the EMR repository | HIGH | MVP | SMALL | AUD-001 | NOT_STARTED |
| [TASK-EMR-002](phase-00-repository-audit/TASK-EMR-002-audit-the-existing-rag-pipeline-end-to-end.md) | Audit the existing RAG pipeline end to end *(EMR source needed)* | HIGH | MVP | MEDIUM | EMR-001 | NOT_STARTED |
| [TASK-EMR-003](phase-00-repository-audit/TASK-EMR-003-identify-reusable-document-processing-modules.md) | Identify reusable document-processing modules *(EMR source needed)* | HIGH | MVP | MEDIUM | EMR-001 | NOT_STARTED |
| [TASK-EMR-004](phase-00-repository-audit/TASK-EMR-004-audit-embedding-implementation.md) | Audit embedding implementation *(EMR source needed)* | MEDIUM | MVP | SMALL | EMR-001 | NOT_STARTED |
| [TASK-EMR-005](phase-00-repository-audit/TASK-EMR-005-audit-hybrid-retrieval-and-bm25.md) | Audit hybrid retrieval and BM25 *(EMR source needed)* | MEDIUM | MVP | SMALL | EMR-001 | NOT_STARTED |
| [TASK-EMR-006](phase-00-repository-audit/TASK-EMR-006-audit-reranking-implementation.md) | Audit reranking implementation *(EMR source needed)* | MEDIUM | MVP | SMALL | EMR-001 | NOT_STARTED |
| [TASK-EMR-007](phase-00-repository-audit/TASK-EMR-007-audit-context-assembly-and-citations.md) | Audit context assembly and citations *(EMR source needed)* | MEDIUM | MVP | SMALL | EMR-001 | NOT_STARTED |
| [TASK-EMR-008](phase-00-repository-audit/TASK-EMR-008-identify-medical-specific-dependencies.md) | Identify medical-specific dependencies *(EMR source needed)* | HIGH | MVP | SMALL | EMR-002, EMR-003, EMR-004, EMR-005, EMR-006, EMR-007 | NOT_STARTED |
| [TASK-EMR-009](phase-00-repository-audit/TASK-EMR-009-define-reusable-module-boundaries.md) | Define reusable module boundaries | HIGH | MVP | SMALL | EMR-008 | NOT_STARTED |
| [TASK-EMR-010](phase-00-repository-audit/TASK-EMR-010-define-yourguilty-migration-interfaces.md) | Define YOURGUILTY migration interfaces | HIGH | MVP | SMALL | EMR-009 | NOT_STARTED |

## Phase 01 — Foundation

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-FND-001](phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md) | Repository layout, tooling and module boundaries | HIGH | MVP | MEDIUM | AUD-006 | NOT_STARTED |
| [TASK-FND-002](phase-01-foundation/TASK-FND-002-configuration-and-secrets-management.md) | Configuration and secrets management | HIGH | MVP | SMALL | FND-001 | NOT_STARTED |
| [TASK-FND-003](phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md) | FastAPI application skeleton | HIGH | MVP | SMALL | FND-001, FND-002 | NOT_STARTED |
| [TASK-FND-004](phase-01-foundation/TASK-FND-004-structured-logging-with-redaction-and-correlation-ids.md) | Structured logging with redaction and correlation IDs | MEDIUM | MVP | SMALL | FND-003 | NOT_STARTED |
| [TASK-FND-005](phase-01-foundation/TASK-FND-005-ci-pipeline-tests-lint-boundaries-semgrep.md) | CI pipeline: tests, lint, boundaries, Semgrep | MEDIUM | MVP | SMALL | FND-001 | NOT_STARTED |
| [TASK-FND-006](phase-01-foundation/TASK-FND-006-docker-compose-for-postgres-and-qdrant.md) | Docker Compose for Postgres and Qdrant | HIGH | MVP | SMALL | FND-002 | NOT_STARTED |
| [TASK-FND-007](phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md) | Domain package: identifiers, enums and base models | HIGH | MVP | MEDIUM | FND-001 | NOT_STARTED |

## Phase 02 — Database

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-DB-001](phase-02-database/TASK-DB-001-sqlalchemy-base-sessions-and-alembic-migrations.md) | SQLAlchemy base, sessions and Alembic migrations | HIGH | MVP | MEDIUM | FND-006, FND-007 | NOT_STARTED |
| [TASK-DB-002](phase-02-database/TASK-DB-002-core-tables-users-cases-characters-agents.md) | Core tables: users, cases, characters, agents | HIGH | MVP | SMALL | DB-001 | NOT_STARTED |
| [TASK-DB-003](phase-02-database/TASK-DB-003-evidence-tables-evidence-versions-documents-chunks-observati.md) | Evidence tables: evidence, versions, documents, chunks, observations | HIGH | MVP | MEDIUM | DB-002 | NOT_STARTED |
| [TASK-DB-004](phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md) | Access-control tables: grants, disclosures, submissions, admission | HIGH | MVP | MEDIUM | DB-003 | NOT_STARTED |
| [TASK-DB-005](phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md) | Trial tables with append-only event log | HIGH | MVP | MEDIUM | DB-002 | NOT_STARTED |
| [TASK-DB-006](phase-02-database/TASK-DB-006-claims-and-timeline-tables.md) | Claims and timeline tables | MEDIUM | MVP | SMALL | DB-003 | NOT_STARTED |
| [TASK-DB-007](phase-02-database/TASK-DB-007-hidden-truth-schema-role-and-privilege-tests.md) | Hidden-truth schema, role and privilege tests | HIGH | MVP | MEDIUM | DB-001 | NOT_STARTED |
| [TASK-DB-008](phase-02-database/TASK-DB-008-permissionservice-core.md) | PermissionService core | HIGH | MVP | LARGE | DB-004, DB-005 | NOT_STARTED |
| [TASK-DB-009](phase-02-database/TASK-DB-009-principal-scoped-repository-layer.md) | Principal-scoped repository layer | HIGH | MVP | MEDIUM | DB-008 | NOT_STARTED |
| [TASK-DB-010](phase-02-database/TASK-DB-010-canary-leak-test-harness.md) | Canary leak-test harness | HIGH | MVP | MEDIUM | DB-008 | NOT_STARTED |
| [TASK-DB-011](phase-02-database/TASK-DB-011-seed-fixtures-for-the-golden-case-skeleton.md) | Seed fixtures for the golden-case skeleton | MEDIUM | MVP | SMALL | DB-005, DB-006 | NOT_STARTED |
| [TASK-DB-012](phase-02-database/TASK-DB-012-row-level-security-evaluation-spike.md) | Row-level security evaluation spike | LOW | RESEARCH | SMALL | DB-008 | NOT_STARTED |
| [TASK-DB-013](phase-02-database/TASK-DB-013-model-call-log-and-cassette-storage-tables.md) | Model call log and cassette storage tables | MEDIUM | MVP | SMALL | DB-001 | NOT_STARTED |

## Phase 03 — Evidence Ingestion

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-ING-001](phase-03-evidence-ingestion/TASK-ING-001-original-file-store-hashing-and-evidence-versions.md) | Original file store, hashing and evidence versions | HIGH | MVP | MEDIUM | DB-003 | NOT_STARTED |
| [TASK-ING-002](phase-03-evidence-ingestion/TASK-ING-002-upload-validation-and-file-safety.md) | Upload validation and file safety | HIGH | MVP | MEDIUM | ING-001 | NOT_STARTED |
| [TASK-ING-003](phase-03-evidence-ingestion/TASK-ING-003-ingestion-job-runner-and-status-machine.md) | Ingestion job runner and status machine | HIGH | MVP | MEDIUM | ING-001 | NOT_STARTED |
| [TASK-ING-004](phase-03-evidence-ingestion/TASK-ING-004-pdf-text-extraction-with-page-locators.md) | PDF text extraction with page locators | HIGH | MVP | MEDIUM | ING-003 | NOT_STARTED |
| [TASK-ING-005](phase-03-evidence-ingestion/TASK-ING-005-ocr-fallback-pipeline.md) | OCR fallback pipeline | HIGH | MVP | MEDIUM | ING-004 | NOT_STARTED |
| [TASK-ING-006](phase-03-evidence-ingestion/TASK-ING-006-normalization-and-structure-aware-chunking.md) | Normalization and structure-aware chunking | HIGH | MVP | MEDIUM | ING-004 | NOT_STARTED |
| [TASK-ING-007](phase-03-evidence-ingestion/TASK-ING-007-image-processing-ocr-exif-and-caption-port.md) | Image processing: OCR, EXIF and caption port | MEDIUM | MVP | MEDIUM | ING-005 | NOT_STARTED |
| [TASK-ING-008](phase-03-evidence-ingestion/TASK-ING-008-time-model-implementation.md) | Time model implementation | HIGH | MVP | MEDIUM | DB-003 | NOT_STARTED |
| [TASK-ING-009](phase-03-evidence-ingestion/TASK-ING-009-derived-observations-with-provenance-and-label-inheritance.md) | Derived observations with provenance and label inheritance | HIGH | MVP | MEDIUM | ING-006, DB-008 | NOT_STARTED |
| [TASK-ING-010](phase-03-evidence-ingestion/TASK-ING-010-audio-transcription-faster-whisper.md) | Audio transcription (faster-whisper) | MEDIUM | POST_MVP | MEDIUM | ING-003, ING-009 | NOT_STARTED |
| [TASK-ING-011](phase-03-evidence-ingestion/TASK-ING-011-speaker-diarization-evaluation.md) | Speaker diarization evaluation | LOW | RESEARCH | MEDIUM | ING-010 | NOT_STARTED |
| [TASK-ING-012](phase-03-evidence-ingestion/TASK-ING-012-video-ffmpeg-wrapper-audio-extraction-and-keyframes.md) | Video: FFmpeg wrapper, audio extraction and keyframes | MEDIUM | POST_MVP | LARGE | ING-003 | NOT_STARTED |
| [TASK-ING-013](phase-03-evidence-ingestion/TASK-ING-013-video-observations-frame-ocr-captions-scene-segments.md) | Video observations: frame OCR, captions, scene segments | MEDIUM | POST_MVP | LARGE | ING-012, ING-007, ING-010 | NOT_STARTED |
| [TASK-ING-014](phase-03-evidence-ingestion/TASK-ING-014-ingestion-api-endpoints.md) | Ingestion API endpoints | MEDIUM | MVP | SMALL | ING-003, FND-003 | NOT_STARTED |
| [TASK-ING-015](phase-03-evidence-ingestion/TASK-ING-015-corrupt-and-malicious-file-handling-tests.md) | Corrupt and malicious file handling tests | HIGH | MVP | MEDIUM | ING-002, ING-006 | NOT_STARTED |

## Phase 04 — Rag

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-RAG-001](phase-04-rag/TASK-RAG-001-chunk-locator-and-citation-schemas.md) | Chunk, locator and citation schemas | HIGH | MVP | SMALL | DB-003, ING-006 | NOT_STARTED |
| [TASK-RAG-002](phase-04-rag/TASK-RAG-002-embedding-service-interface-and-bge-m3-implementation.md) | Embedding service interface and BGE-M3 implementation | HIGH | MVP | MEDIUM | AUD-002, FND-007 | NOT_STARTED |
| [TASK-RAG-003](phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md) | Qdrant setup and scoped collection manager | HIGH | MVP | LARGE | FND-006, RAG-001, DB-008 | NOT_STARTED |
| [TASK-RAG-004](phase-04-rag/TASK-RAG-004-scoped-lexical-index-bm25-or-qdrant-sparse.md) | Scoped lexical index (BM25 or Qdrant sparse) | HIGH | MVP | MEDIUM | RAG-003 | NOT_STARTED |
| [TASK-RAG-005](phase-04-rag/TASK-RAG-005-indexing-pipeline-driven-by-label-events.md) | Indexing pipeline driven by label events | HIGH | MVP | MEDIUM | RAG-002, RAG-003, RAG-004, ING-009 | NOT_STARTED |
| [TASK-RAG-006](phase-04-rag/TASK-RAG-006-hybrid-retrieval-with-reciprocal-rank-fusion.md) | Hybrid retrieval with Reciprocal Rank Fusion | HIGH | MVP | MEDIUM | RAG-005 | NOT_STARTED |
| [TASK-RAG-007](phase-04-rag/TASK-RAG-007-cross-encoder-reranker-integration.md) | Cross-encoder reranker integration | MEDIUM | MVP | MEDIUM | AUD-002, RAG-006 | NOT_STARTED |
| [TASK-RAG-008](phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md) | Permission-aware retrieval service | HIGH | MVP | LARGE | RAG-006, DB-008, DB-010 | NOT_STARTED |
| [TASK-RAG-009](phase-04-rag/TASK-RAG-009-query-rewriting-and-multi-query-bounded.md) | Query rewriting and multi-query (bounded) | MEDIUM | MVP | MEDIUM | RAG-008, HAR-006 | NOT_STARTED |
| [TASK-RAG-010](phase-04-rag/TASK-RAG-010-temporal-retrieval.md) | Temporal retrieval | HIGH | MVP | MEDIUM | RAG-008, ING-008 | NOT_STARTED |
| [TASK-RAG-011](phase-04-rag/TASK-RAG-011-claim-ledger-service.md) | Claim ledger service | HIGH | MVP | MEDIUM | DB-006, DB-008 | NOT_STARTED |
| [TASK-RAG-012](phase-04-rag/TASK-RAG-012-claim-oriented-retrieval-support-contradict-contextualize.md) | Claim-oriented retrieval (support/contradict/contextualize) | HIGH | MVP | LARGE | RAG-008, RAG-011 | NOT_STARTED |
| [TASK-RAG-013](phase-04-rag/TASK-RAG-013-context-assembly-citations-and-quote-verification.md) | Context assembly, citations and quote verification | HIGH | MVP | MEDIUM | RAG-008 | NOT_STARTED |
| [TASK-RAG-014](phase-04-rag/TASK-RAG-014-agent-retrieval-policies.md) | Agent retrieval policies | HIGH | MVP | MEDIUM | RAG-012, RAG-013 | NOT_STARTED |
| [TASK-RAG-015](phase-04-rag/TASK-RAG-015-cross-modal-retrieval-over-observations.md) | Cross-modal retrieval over observations | MEDIUM | POST_MVP | MEDIUM | RAG-008, ING-009 | NOT_STARTED |
| [TASK-RAG-016](phase-04-rag/TASK-RAG-016-contradiction-detection-deterministic-checks-and-llm-candida.md) | Contradiction detection: deterministic checks and LLM candidates | HIGH | MVP | LARGE | RAG-011, HAR-006 | NOT_STARTED |
| [TASK-RAG-017](phase-04-rag/TASK-RAG-017-graph-based-retrieval-networkx.md) | Graph-based retrieval (NetworkX) | LOW | POST_MVP | MEDIUM | RAG-011 | NOT_STARTED |
| [TASK-RAG-018](phase-04-rag/TASK-RAG-018-legal-knowledge-ingestion-filtered-open-india-law-subset.md) | Legal knowledge ingestion (filtered Open India Law subset) | LOW | POST_MVP | LARGE | RAG-005, AUD-004 | NOT_STARTED |
| [TASK-RAG-019](phase-04-rag/TASK-RAG-019-rag-evaluation-tests-on-the-golden-case.md) | RAG evaluation tests on the golden case | MEDIUM | MVP | MEDIUM | RAG-014, TRU-007 | NOT_STARTED |
| [TASK-EMR-011](phase-04-rag/TASK-EMR-011-migrate-generic-document-ingestion-utilities.md) | Migrate generic document-ingestion utilities *(EMR source needed)* | HIGH | MVP | MEDIUM | EMR-010, FND-001 | NOT_STARTED |
| [TASK-EMR-012](phase-04-rag/TASK-EMR-012-adapt-retrieval-for-case-level-isolation.md) | Adapt retrieval for case-level isolation *(EMR source needed)* | HIGH | MVP | MEDIUM | EMR-011, RAG-003 | NOT_STARTED |
| [TASK-EMR-013](phase-04-rag/TASK-EMR-013-integrate-migrated-retrieval-with-permissionservice.md) | Integrate migrated retrieval with PermissionService | HIGH | MVP | SMALL | EMR-012, RAG-008 | NOT_STARTED |
| [TASK-EMR-014](phase-04-rag/TASK-EMR-014-implement-provenance-on-migrated-chunks.md) | Implement provenance on migrated chunks | MEDIUM | MVP | SMALL | EMR-011, ING-009 | NOT_STARTED |
| [TASK-EMR-015](phase-04-rag/TASK-EMR-015-validate-migrated-pipeline-with-courtroom-test-cases.md) | Validate migrated pipeline with courtroom test cases | HIGH | MVP | MEDIUM | EMR-013, EMR-014, TRU-007 | NOT_STARTED |

## Phase 05 — Truth Engine

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-TRU-001](phase-05-truth-engine/TASK-TRU-001-case-bundle-and-truth-package-schemas.md) | Case Bundle and Truth Package schemas | HIGH | MVP | MEDIUM | FND-007 | NOT_STARTED |
| [TASK-TRU-002](phase-05-truth-engine/TASK-TRU-002-truth-store-implementation-and-isolation-tests.md) | Truth store implementation and isolation tests | HIGH | MVP | MEDIUM | DB-007, TRU-001 | NOT_STARTED |
| [TASK-TRU-003](phase-05-truth-engine/TASK-TRU-003-hand-authored-golden-case-data-files.md) | Hand-authored golden case (data files) | HIGH | MVP | LARGE | TRU-001 | NOT_STARTED |
| [TASK-TRU-004](phase-05-truth-engine/TASK-TRU-004-timeline-and-world-validators.md) | Timeline and world validators | HIGH | MVP | MEDIUM | TRU-001 | NOT_STARTED |
| [TASK-TRU-005](phase-05-truth-engine/TASK-TRU-005-reference-integrity-and-perception-feasibility-validators.md) | Reference integrity and perception-feasibility validators | HIGH | MVP | MEDIUM | TRU-004 | NOT_STARTED |
| [TASK-TRU-006](phase-05-truth-engine/TASK-TRU-006-bundle-publisher-grants-knowledge-sheets-memory-seeds.md) | Bundle publisher: grants, knowledge sheets, memory seeds | HIGH | MVP | LARGE | TRU-002, DB-004, DB-011 | NOT_STARTED |
| [TASK-TRU-007](phase-05-truth-engine/TASK-TRU-007-golden-case-validation-and-publication-end-to-end.md) | Golden case validation and publication end to end | HIGH | MVP | SMALL | TRU-003, TRU-005, TRU-006 | NOT_STARTED |
| [TASK-TRU-008](phase-05-truth-engine/TASK-TRU-008-llm-skeleton-generator-events-entities-places.md) | LLM skeleton generator (events, entities, places) | MEDIUM | MVP | LARGE | HAR-006, TRU-004 | NOT_STARTED |
| [TASK-TRU-009](phase-05-truth-engine/TASK-TRU-009-character-profile-and-perception-filter-generator.md) | Character profile and perception-filter generator | MEDIUM | MVP | MEDIUM | TRU-008, TRU-005 | NOT_STARTED |
| [TASK-TRU-010](phase-05-truth-engine/TASK-TRU-010-witness-and-suspect-knowledge-generation-with-honesty-profil.md) | Witness and suspect knowledge generation with honesty profiles | MEDIUM | MVP | MEDIUM | TRU-009 | NOT_STARTED |
| [TASK-TRU-011](phase-05-truth-engine/TASK-TRU-011-evidence-renderers-from-facts.md) | Evidence renderers from facts | MEDIUM | MVP | LARGE | TRU-008 | NOT_STARTED |
| [TASK-TRU-012](phase-05-truth-engine/TASK-TRU-012-contradiction-planner-and-registry.md) | Contradiction planner and registry | MEDIUM | MVP | MEDIUM | TRU-010, TRU-011 | NOT_STARTED |
| [TASK-TRU-013](phase-05-truth-engine/TASK-TRU-013-round-trip-extraction-consistency-check.md) | Round-trip extraction consistency check | MEDIUM | MVP | MEDIUM | TRU-011, HAR-006 | NOT_STARTED |
| [TASK-TRU-014](phase-05-truth-engine/TASK-TRU-014-case-consistency-orchestration-deterministic-gate-llm-adviso.md) | Case consistency orchestration (deterministic gate + LLM advisory) | MEDIUM | MVP | MEDIUM | TRU-005, TRU-013 | NOT_STARTED |
| [TASK-TRU-015](phase-05-truth-engine/TASK-TRU-015-solvability-check.md) | Solvability check | LOW | MVP | MEDIUM | TRU-012 | NOT_STARTED |
| [TASK-TRU-016](phase-05-truth-engine/TASK-TRU-016-synthetic-case-dataset-export-and-evaluation-labels.md) | Synthetic case dataset export and evaluation labels | MEDIUM | POST_MVP | SMALL | TRU-014 | NOT_STARTED |
| [TASK-TRU-017](phase-05-truth-engine/TASK-TRU-017-synthetic-audio-video-evidence-generation-research.md) | Synthetic audio/video evidence generation research | LOW | RESEARCH | MEDIUM | TRU-011 | NOT_STARTED |

## Phase 06 — Agent Harness

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-HAR-001](phase-06-agent-harness/TASK-HAR-001-agentpolicy-executionlimits-and-policy-registry-format.md) | AgentPolicy, ExecutionLimits and policy registry format | HIGH | MVP | SMALL | FND-007 | NOT_STARTED |
| [TASK-HAR-002](phase-06-agent-harness/TASK-HAR-002-provider-interface-model-registry-and-provider-leak-lint.md) | Provider interface, model registry and provider-leak lint | HIGH | MVP | MEDIUM | FND-007, AUD-007 | NOT_STARTED |
| [TASK-HAR-003](phase-06-agent-harness/TASK-HAR-003-openai-compatible-provider-adapter.md) | OpenAI-compatible provider adapter | HIGH | MVP | MEDIUM | HAR-002 | NOT_STARTED |
| [TASK-HAR-004](phase-06-agent-harness/TASK-HAR-004-local-llama-cpp-specifics-grammar-vision.md) | Local llama.cpp specifics (grammar, vision) | MEDIUM | MVP | MEDIUM | HAR-003 | NOT_STARTED |
| [TASK-HAR-005](phase-06-agent-harness/TASK-HAR-005-model-router.md) | Model router | HIGH | MVP | MEDIUM | HAR-003 | NOT_STARTED |
| [TASK-HAR-006](phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md) | Structured output engine with repair loop | HIGH | MVP | MEDIUM | HAR-003 | NOT_STARTED |
| [TASK-HAR-007](phase-06-agent-harness/TASK-HAR-007-contextbuilder-principal-scoped.md) | ContextBuilder (principal-scoped) | HIGH | MVP | MEDIUM | DB-008, HAR-001 | NOT_STARTED |
| [TASK-HAR-008](phase-06-agent-harness/TASK-HAR-008-scoped-memory-manager.md) | Scoped memory manager | HIGH | MVP | MEDIUM | DB-002, DB-008 | NOT_STARTED |
| [TASK-HAR-009](phase-06-agent-harness/TASK-HAR-009-tool-registry-with-permission-scoping.md) | Tool registry with permission scoping | HIGH | MVP | MEDIUM | HAR-001, DB-008 | NOT_STARTED |
| [TASK-HAR-010](phase-06-agent-harness/TASK-HAR-010-guardrails-untrusted-text-handling-and-output-scanning.md) | Guardrails: untrusted-text handling and output scanning | HIGH | MVP | MEDIUM | HAR-006, DB-010 | NOT_STARTED |
| [TASK-HAR-011](phase-06-agent-harness/TASK-HAR-011-execution-limits-timeouts-and-error-taxonomy.md) | Execution limits, timeouts and error taxonomy | MEDIUM | MVP | SMALL | HAR-006 | NOT_STARTED |
| [TASK-HAR-012](phase-06-agent-harness/TASK-HAR-012-model-call-logging-and-cassette-record-replay.md) | Model-call logging and cassette record/replay | HIGH | MVP | MEDIUM | DB-013, HAR-003 | NOT_STARTED |
| [TASK-HAR-013](phase-06-agent-harness/TASK-HAR-013-tracing-integration-with-redaction.md) | Tracing integration with redaction | LOW | OPTIONAL | MEDIUM | HAR-012 | NOT_STARTED |
| [TASK-HAR-014](phase-06-agent-harness/TASK-HAR-014-harness-integration-test-with-fake-model.md) | Harness integration test with fake model | HIGH | MVP | MEDIUM | HAR-007, HAR-008, HAR-009, HAR-010, HAR-011, HAR-012 | NOT_STARTED |

## Phase 07 — Governance

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-GOV-001](phase-07-governance/TASK-GOV-001-action-schemas-and-envelope.md) | Action schemas and envelope | HIGH | MVP | MEDIUM | FND-007 | NOT_STARTED |
| [TASK-GOV-002](phase-07-governance/TASK-GOV-002-actionschemavalidator.md) | ActionSchemaValidator | HIGH | MVP | SMALL | GOV-001 | NOT_STARTED |
| [TASK-GOV-003](phase-07-governance/TASK-GOV-003-agentpolicyregistry-and-role-phase-action-matrix.md) | AgentPolicyRegistry and role/phase/action matrix | HIGH | MVP | MEDIUM | GOV-001, HAR-001 | NOT_STARTED |
| [TASK-GOV-004](phase-07-governance/TASK-GOV-004-authorizationengine.md) | AuthorizationEngine | HIGH | MVP | MEDIUM | GOV-003, DB-008 | NOT_STARTED |
| [TASK-GOV-005](phase-07-governance/TASK-GOV-005-proceduralruleengine.md) | ProceduralRuleEngine | HIGH | MVP | LARGE | GOV-003, DB-005 | NOT_STARTED |
| [TASK-GOV-006](phase-07-governance/TASK-GOV-006-evidenceintegrityvalidator.md) | EvidenceIntegrityValidator | HIGH | MVP | MEDIUM | GOV-004, RAG-013 | NOT_STARTED |
| [TASK-GOV-007](phase-07-governance/TASK-GOV-007-semanticevaluator-advisory.md) | SemanticEvaluator (advisory) | MEDIUM | MVP | MEDIUM | GOV-006, HAR-006 | NOT_STARTED |
| [TASK-GOV-008](phase-07-governance/TASK-GOV-008-validationorchestrator-and-rejection-contract.md) | ValidationOrchestrator and rejection contract | HIGH | MVP | MEDIUM | GOV-002, GOV-004, GOV-005, GOV-006 | NOT_STARTED |
| [TASK-GOV-009](phase-07-governance/TASK-GOV-009-authorized-executor.md) | Authorized Executor | HIGH | MVP | LARGE | GOV-008, DB-005 | NOT_STARTED |
| [TASK-GOV-010](phase-07-governance/TASK-GOV-010-hidden-truth-exposure-output-guard.md) | Hidden-truth exposure output guard | HIGH | MVP | SMALL | HAR-010, TRU-002 | NOT_STARTED |
| [TASK-GOV-011](phase-07-governance/TASK-GOV-011-governance-test-suite.md) | Governance test suite | HIGH | MVP | MEDIUM | GOV-009 | NOT_STARTED |
| [TASK-GOV-012](phase-07-governance/TASK-GOV-012-ruling-redaction-check.md) | Ruling redaction check | MEDIUM | MVP | SMALL | GOV-009 | NOT_STARTED |

## Phase 08 — Orchestration

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-ORC-001](phase-08-orchestration/TASK-ORC-001-trial-state-machine-and-phase-definitions.md) | Trial state machine and phase definitions | HIGH | MVP | MEDIUM | GOV-009 | NOT_STARTED |
| [TASK-ORC-002](phase-08-orchestration/TASK-ORC-002-event-log-service-and-spectator-event-schema.md) | Event log service and spectator event schema | HIGH | MVP | MEDIUM | DB-005, GOV-009 | NOT_STARTED |
| [TASK-ORC-003](phase-08-orchestration/TASK-ORC-003-turn-scheduler-and-turn-tokens.md) | Turn scheduler and turn tokens | HIGH | MVP | MEDIUM | ORC-001, GOV-004 | NOT_STARTED |
| [TASK-ORC-004](phase-08-orchestration/TASK-ORC-004-evidence-workflow-state-machine.md) | Evidence workflow state machine | HIGH | MVP | MEDIUM | ORC-001, DB-004 | NOT_STARTED |
| [TASK-ORC-005](phase-08-orchestration/TASK-ORC-005-langgraph-parent-graph-and-trialstate.md) | LangGraph parent graph and TrialState | HIGH | MVP | MEDIUM | ORC-003 | NOT_STARTED |
| [TASK-ORC-006](phase-08-orchestration/TASK-ORC-006-examination-and-objection-review-subgraphs.md) | Examination and objection-review subgraphs | HIGH | MVP | LARGE | ORC-005 | NOT_STARTED |
| [TASK-ORC-007](phase-08-orchestration/TASK-ORC-007-evidence-submission-subgraph.md) | Evidence submission subgraph | HIGH | MVP | MEDIUM | ORC-005, ORC-004 | NOT_STARTED |
| [TASK-ORC-008](phase-08-orchestration/TASK-ORC-008-investigation-and-suspect-interview-subgraphs.md) | Investigation and suspect-interview subgraphs | MEDIUM | MVP | MEDIUM | ORC-005 | NOT_STARTED |
| [TASK-ORC-009](phase-08-orchestration/TASK-ORC-009-jury-subgraph-parallel-isolated-votes-and-deliberation.md) | Jury subgraph (parallel isolated votes and deliberation) | HIGH | MVP | LARGE | ORC-005 | NOT_STARTED |
| [TASK-ORC-010](phase-08-orchestration/TASK-ORC-010-checkpointer-recovery-timeouts-and-duplicate-protection.md) | Checkpointer, recovery, timeouts and duplicate protection | HIGH | MVP | LARGE | ORC-005, ORC-002 | NOT_STARTED |
| [TASK-ORC-011](phase-08-orchestration/TASK-ORC-011-scripted-fake-agents-and-orchestration-test-suite.md) | Scripted fake agents and orchestration test suite | HIGH | MVP | MEDIUM | ORC-006, ORC-007, ORC-008, ORC-009, ORC-010 | NOT_STARTED |
| [TASK-ORC-012](phase-08-orchestration/TASK-ORC-012-presentation-event-mapper.md) | Presentation event mapper | MEDIUM | MVP | SMALL | ORC-002 | NOT_STARTED |

## Phase 09 — Specialist Agents

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-AGT-001](phase-09-specialist-agents/TASK-AGT-001-judge-agent.md) | Judge agent | HIGH | MVP | LARGE | HAR-014, GOV-011, ORC-011, RAG-014 | NOT_STARTED |
| [TASK-AGT-002](phase-09-specialist-agents/TASK-AGT-002-prosecutor-agent-and-private-workspace.md) | Prosecutor agent and private workspace | HIGH | MVP | LARGE | HAR-014, GOV-011, ORC-011, RAG-014 | NOT_STARTED |
| [TASK-AGT-003](phase-09-specialist-agents/TASK-AGT-003-defense-agent-workspace-and-existence-hiding.md) | Defense agent, workspace and existence-hiding | HIGH | MVP | LARGE | HAR-014, GOV-011, ORC-011, RAG-014 | NOT_STARTED |
| [TASK-AGT-004](phase-09-specialist-agents/TASK-AGT-004-detective-agent-and-investigation-workflow.md) | Detective agent and investigation workflow | MEDIUM | MVP | LARGE | HAR-014, GOV-011, ORC-011, RAG-014, TRU-007 | NOT_STARTED |
| [TASK-AGT-005](phase-09-specialist-agents/TASK-AGT-005-witness-agent-and-knowledge-sheet-loading.md) | Witness agent and knowledge-sheet loading | HIGH | MVP | LARGE | HAR-014, GOV-011, ORC-011, RAG-014, TRU-006 | NOT_STARTED |
| [TASK-AGT-006](phase-09-specialist-agents/TASK-AGT-006-claim-extraction-service-court-reporter.md) | Claim extraction service (Court Reporter) | HIGH | MVP | MEDIUM | HAR-006, RAG-011 | NOT_STARTED |
| [TASK-AGT-007](phase-09-specialist-agents/TASK-AGT-007-knowledge-boundary-checker.md) | Knowledge Boundary Checker | HIGH | MVP | MEDIUM | AGT-006, TRU-006 | NOT_STARTED |
| [TASK-AGT-008](phase-09-specialist-agents/TASK-AGT-008-suspect-agent-and-privileged-channel.md) | Suspect agent and privileged channel | HIGH | MVP | LARGE | AGT-005, AGT-007 | NOT_STARTED |
| [TASK-AGT-009](phase-09-specialist-agents/TASK-AGT-009-jury-agents-a-b-c.md) | Jury agents A/B/C | HIGH | MVP | MEDIUM | HAR-014, GOV-011, ORC-011, RAG-014 | NOT_STARTED |
| [TASK-AGT-010](phase-09-specialist-agents/TASK-AGT-010-prompt-regression-set-for-all-roles.md) | Prompt regression set for all roles | MEDIUM | MVP | MEDIUM | AGT-001, AGT-002, AGT-003, AGT-004, AGT-005, AGT-008, AGT-009 | NOT_STARTED |

## Phase 10 — Trial Integration

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-TRL-001](phase-10-trial-integration/TASK-TRL-001-end-to-end-trial-runner-on-the-golden-case.md) | End-to-end trial runner on the golden case | HIGH | MVP | LARGE | AGT-001, AGT-002, AGT-003, AGT-004, AGT-005, AGT-007, AGT-008, AGT-009 | NOT_STARTED |
| [TASK-TRL-002](phase-10-trial-integration/TASK-TRL-002-verdict-report-generator.md) | Verdict report generator | MEDIUM | MVP | MEDIUM | TRL-001 | NOT_STARTED |
| [TASK-TRL-003](phase-10-trial-integration/TASK-TRL-003-trial-control-api.md) | Trial control API | HIGH | MVP | MEDIUM | TRL-001, FND-003 | NOT_STARTED |
| [TASK-TRL-004](phase-10-trial-integration/TASK-TRL-004-spectator-websocket-and-event-backfill.md) | Spectator WebSocket and event backfill | HIGH | MVP | MEDIUM | ORC-012, TRL-003 | NOT_STARTED |
| [TASK-TRL-005](phase-10-trial-integration/TASK-TRL-005-replay-and-benchmark-harness.md) | Replay and benchmark harness | HIGH | MVP | MEDIUM | TRL-001, HAR-012 | NOT_STARTED |
| [TASK-TRL-006](phase-10-trial-integration/TASK-TRL-006-jury-mode-configuration-advisory-binding-and-tie-rules.md) | Jury mode configuration (advisory/binding) and tie rules | MEDIUM | MVP | SMALL | TRL-001 | NOT_STARTED |
| [TASK-TRL-007](phase-10-trial-integration/TASK-TRL-007-provider-comparison-runs-a-d.md) | Provider comparison runs A–D | LOW | OPTIONAL | MEDIUM | TRL-005 | NOT_STARTED |
| [TASK-TRL-008](phase-10-trial-integration/TASK-TRL-008-post-trial-truth-comparison-evaluation-only.md) | Post-trial truth comparison (evaluation-only) | LOW | MVP | SMALL | TRU-002, TRL-002 | NOT_STARTED |

## Phase 11 — Frontend

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-FE-001](phase-11-frontend/TASK-FE-001-frontend-shell-routing-and-generated-api-client.md) | Frontend shell, routing and generated API client | HIGH | MVP | MEDIUM | TRL-003 | NOT_STARTED |
| [TASK-FE-002](phase-11-frontend/TASK-FE-002-dashboard-and-case-management.md) | Dashboard and case management | MEDIUM | MVP | MEDIUM | FE-001 | NOT_STARTED |
| [TASK-FE-003](phase-11-frontend/TASK-FE-003-case-creation-ui-and-job-status.md) | Case creation UI and job status | MEDIUM | MVP | SMALL | FE-002 | NOT_STARTED |
| [TASK-FE-004](phase-11-frontend/TASK-FE-004-evidence-viewer.md) | Evidence viewer | HIGH | MVP | LARGE | FE-002 | NOT_STARTED |
| [TASK-FE-005](phase-11-frontend/TASK-FE-005-evidence-upload-ui.md) | Evidence upload UI | LOW | POST_MVP | SMALL | FE-004 | NOT_STARTED |
| [TASK-FE-006](phase-11-frontend/TASK-FE-006-websocket-client-with-resume-and-event-store.md) | WebSocket client with resume and event store | HIGH | MVP | MEDIUM | TRL-004, FE-001 | NOT_STARTED |
| [TASK-FE-007](phase-11-frontend/TASK-FE-007-transcript-view-with-citations.md) | Transcript view with citations | MEDIUM | MVP | MEDIUM | FE-006, FE-004 | NOT_STARTED |
| [TASK-FE-008](phase-11-frontend/TASK-FE-008-agent-status-panel.md) | Agent status panel | LOW | MVP | SMALL | FE-006 | NOT_STARTED |
| [TASK-FE-009](phase-11-frontend/TASK-FE-009-trial-controls.md) | Trial controls | MEDIUM | MVP | SMALL | FE-006 | NOT_STARTED |
| [TASK-FE-010](phase-11-frontend/TASK-FE-010-verdict-report-view.md) | Verdict report view | MEDIUM | MVP | MEDIUM | FE-002, TRL-002 | NOT_STARTED |
| [TASK-FE-011](phase-11-frontend/TASK-FE-011-frontend-e2e-tests-playwright.md) | Frontend E2E tests (Playwright) | MEDIUM | MVP | MEDIUM | FE-007, FE-009, FE-010 | NOT_STARTED |

## Phase 12 — Courtroom Presentation

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-CRT-001](phase-12-courtroom-presentation/TASK-CRT-001-courtroom-renderer-decision-spike-adr-012.md) | Courtroom renderer decision spike (ADR-012) | HIGH | RESEARCH | MEDIUM | FE-001, ORC-012 | NOT_STARTED |
| [TASK-CRT-002](phase-12-courtroom-presentation/TASK-CRT-002-courtroomrenderer-interface-and-presentationplanner.md) | CourtroomRenderer interface and PresentationPlanner | HIGH | MVP | MEDIUM | CRT-001, FE-006 | NOT_STARTED |
| [TASK-CRT-003](phase-12-courtroom-presentation/TASK-CRT-003-scene-and-sprite-system-with-placeholder-assets.md) | Scene and sprite system with placeholder assets | HIGH | MVP | MEDIUM | CRT-002 | NOT_STARTED |
| [TASK-CRT-004](phase-12-courtroom-presentation/TASK-CRT-004-dialogue-box.md) | Dialogue box | MEDIUM | MVP | SMALL | CRT-003 | NOT_STARTED |
| [TASK-CRT-005](phase-12-courtroom-presentation/TASK-CRT-005-expressions-and-talking-animations.md) | Expressions and talking animations | MEDIUM | MVP | MEDIUM | CRT-003 | NOT_STARTED |
| [TASK-CRT-006](phase-12-courtroom-presentation/TASK-CRT-006-objection-and-ruling-sequences.md) | Objection and ruling sequences | MEDIUM | MVP | MEDIUM | CRT-004, CRT-005 | NOT_STARTED |
| [TASK-CRT-007](phase-12-courtroom-presentation/TASK-CRT-007-evidence-presentation-overlay.md) | Evidence presentation overlay | MEDIUM | MVP | MEDIUM | CRT-004, FE-004 | NOT_STARTED |
| [TASK-CRT-008](phase-12-courtroom-presentation/TASK-CRT-008-camera-effects-and-scene-transitions.md) | Camera effects and scene transitions | LOW | MVP | MEDIUM | CRT-003 | NOT_STARTED |
| [TASK-CRT-009](phase-12-courtroom-presentation/TASK-CRT-009-audio-manager.md) | Audio manager | MEDIUM | MVP | MEDIUM | CRT-002 | NOT_STARTED |
| [TASK-CRT-010](phase-12-courtroom-presentation/TASK-CRT-010-asset-pipeline-and-licensing-record.md) | Asset pipeline and licensing record | LOW | OPTIONAL | SMALL | CRT-003 | NOT_STARTED |
| [TASK-CRT-011](phase-12-courtroom-presentation/TASK-CRT-011-replay-mode-and-speed-skip-controls.md) | Replay mode and speed/skip controls | MEDIUM | MVP | MEDIUM | CRT-006, FE-009 | NOT_STARTED |
| [TASK-CRT-012](phase-12-courtroom-presentation/TASK-CRT-012-presentation-performance-and-visual-regression-tests.md) | Presentation performance and visual regression tests | LOW | POST_MVP | MEDIUM | CRT-006 | NOT_STARTED |

## Phase 13 — Testing And Hardening

| ID | Title | Priority | Scope | Complexity | Dependencies | Status |
|---|---|---|---|---|---|---|
| [TASK-TST-001](phase-13-testing-and-hardening/TASK-TST-001-permission-leak-suite-all-paths.md) | Permission-leak suite (all paths) | HIGH | MVP | LARGE | TRL-001 | NOT_STARTED |
| [TASK-TST-002](phase-13-testing-and-hardening/TASK-TST-002-hidden-truth-exposure-suite.md) | Hidden-truth exposure suite | HIGH | MVP | MEDIUM | TRL-001 | NOT_STARTED |
| [TASK-TST-003](phase-13-testing-and-hardening/TASK-TST-003-unauthorized-action-and-invalid-reference-suite.md) | Unauthorized-action and invalid-reference suite | HIGH | MVP | MEDIUM | GOV-011 | NOT_STARTED |
| [TASK-TST-004](phase-13-testing-and-hardening/TASK-TST-004-provider-outage-and-retry-tests.md) | Provider outage and retry tests | MEDIUM | MVP | MEDIUM | HAR-012, ORC-010 | NOT_STARTED |
| [TASK-TST-005](phase-13-testing-and-hardening/TASK-TST-005-langgraph-recovery-and-duplicate-event-tests.md) | LangGraph recovery and duplicate-event tests | HIGH | MVP | MEDIUM | ORC-011 | NOT_STARTED |
| [TASK-TST-006](phase-13-testing-and-hardening/TASK-TST-006-malicious-pdf-and-corrupt-media-suite.md) | Malicious PDF and corrupt media suite | MEDIUM | MVP | MEDIUM | ING-015, HAR-010 | NOT_STARTED |
| [TASK-TST-007](phase-13-testing-and-hardening/TASK-TST-007-agent-metric-implementations.md) | Agent metric implementations | MEDIUM | MVP | LARGE | TRL-005 | NOT_STARTED |
| [TASK-TST-008](phase-13-testing-and-hardening/TASK-TST-008-rag-metric-implementations-and-ablations.md) | RAG metric implementations and ablations | MEDIUM | MVP | MEDIUM | RAG-019 | NOT_STARTED |
| [TASK-TST-009](phase-13-testing-and-hardening/TASK-TST-009-observability-choose-and-deploy-one-tracer.md) | Observability: choose and deploy one tracer | LOW | OPTIONAL | MEDIUM | HAR-013, TRL-001 | NOT_STARTED |
| [TASK-TST-010](phase-13-testing-and-hardening/TASK-TST-010-security-scan-and-dependency-license-audit.md) | Security scan and dependency/license audit | MEDIUM | MVP | SMALL | FND-005 | NOT_STARTED |
| [TASK-TST-011](phase-13-testing-and-hardening/TASK-TST-011-cost-latency-and-completion-report.md) | Cost, latency and completion report | LOW | POST_MVP | SMALL | TRL-005 | NOT_STARTED |
| [TASK-TST-012](phase-13-testing-and-hardening/TASK-TST-012-golden-case-regression-pack-in-ci.md) | Golden-case regression pack in CI | HIGH | MVP | MEDIUM | TRL-001, HAR-012 | NOT_STARTED |
| [TASK-TST-013](phase-13-testing-and-hardening/TASK-TST-013-jury-independence-and-judge-correctness-evaluations.md) | Jury independence and judge correctness evaluations | MEDIUM | MVP | MEDIUM | TRL-001, AGT-009 | NOT_STARTED |
