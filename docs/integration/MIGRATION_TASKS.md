# EMR Migration Tasks

Task files live in `docs/tasks/`. **Source access: BLOCKED** until the EMR repository path is provided. These tasks may be expanded after TASK-EMR-002..008.

| ID | Title | Phase | Depends on | Status |
|---|---|---|---|---|
| [TASK-EMR-001](../tasks/phase-00-repository-audit/TASK-EMR-001-locate-and-inspect-the-emr-repository.md) | Locate and inspect the EMR repository | 0 | AUD-001 | NOT_STARTED |
| [TASK-EMR-002](../tasks/phase-00-repository-audit/TASK-EMR-002-audit-the-existing-rag-pipeline-end-to-end.md) | Audit the existing RAG pipeline end to end | 0 | EMR-001 | NOT_STARTED |
| [TASK-EMR-003](../tasks/phase-00-repository-audit/TASK-EMR-003-identify-reusable-document-processing-modules.md) | Identify reusable document-processing modules | 0 | EMR-001 | NOT_STARTED |
| [TASK-EMR-004](../tasks/phase-00-repository-audit/TASK-EMR-004-audit-embedding-implementation.md) | Audit embedding implementation | 0 | EMR-001 | NOT_STARTED |
| [TASK-EMR-005](../tasks/phase-00-repository-audit/TASK-EMR-005-audit-hybrid-retrieval-and-bm25.md) | Audit hybrid retrieval and BM25 | 0 | EMR-001 | NOT_STARTED |
| [TASK-EMR-006](../tasks/phase-00-repository-audit/TASK-EMR-006-audit-reranking-implementation.md) | Audit reranking implementation | 0 | EMR-001 | NOT_STARTED |
| [TASK-EMR-007](../tasks/phase-00-repository-audit/TASK-EMR-007-audit-context-assembly-and-citations.md) | Audit context assembly and citations | 0 | EMR-001 | NOT_STARTED |
| [TASK-EMR-008](../tasks/phase-00-repository-audit/TASK-EMR-008-identify-medical-specific-dependencies.md) | Identify medical-specific dependencies | 0 | EMR-002 EMR-003 EMR-004 EMR-005 EMR-006 EMR-007 | NOT_STARTED |
| [TASK-EMR-009](../tasks/phase-00-repository-audit/TASK-EMR-009-define-reusable-module-boundaries.md) | Define reusable module boundaries | 0 | EMR-008 | NOT_STARTED |
| [TASK-EMR-010](../tasks/phase-00-repository-audit/TASK-EMR-010-define-yourguilty-migration-interfaces.md) | Define YOURGUILTY migration interfaces | 0 | EMR-009 | NOT_STARTED |
| [TASK-EMR-011](../tasks/phase-04-rag/TASK-EMR-011-migrate-generic-document-ingestion-utilities.md) | Migrate generic document-ingestion utilities | 4 | EMR-010 FND-001 | NOT_STARTED |
| [TASK-EMR-012](../tasks/phase-04-rag/TASK-EMR-012-adapt-retrieval-for-case-level-isolation.md) | Adapt retrieval for case-level isolation | 4 | EMR-011 RAG-003 | NOT_STARTED |
| [TASK-EMR-013](../tasks/phase-04-rag/TASK-EMR-013-integrate-migrated-retrieval-with-permissionservice.md) | Integrate migrated retrieval with PermissionService | 4 | EMR-012 RAG-008 | NOT_STARTED |
| [TASK-EMR-014](../tasks/phase-04-rag/TASK-EMR-014-implement-provenance-on-migrated-chunks.md) | Implement provenance on migrated chunks | 4 | EMR-011 ING-009 | NOT_STARTED |
| [TASK-EMR-015](../tasks/phase-04-rag/TASK-EMR-015-validate-migrated-pipeline-with-courtroom-test-cases.md) | Validate migrated pipeline with courtroom test cases | 4 | EMR-013 EMR-014 TRU-007 | NOT_STARTED |

Information AGY must obtain from the owner before EMR-001: repository path, branch/commit to audit, whether tests/data can be run locally, and whether model weights are available offline. Do not invent file names, classes or endpoints.
