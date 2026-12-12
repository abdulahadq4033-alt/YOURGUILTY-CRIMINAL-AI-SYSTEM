# EMR Component Audit (template, awaiting repository access)

Status: **BLOCKED — awaiting EMR repository path.** AGY must fill this file during TASK-EMR-001..008; do not guess contents.

## Inputs AGY must obtain
Path to the EMR repo; `git log` summary; dependency manifests (`requirements*.txt`/`pyproject.toml`, `package.json`); test suite and results; config files; README/docs; any evaluation outputs.

## Hypothesized classification (starting point only; actual decision after inspection)
| Category | Candidates (from owner's description) |
|---|---|
| A — reusable with minimal change | PDF extraction utilities, OCR processing, text cleaning, document normalization, chunking utilities, embedding wrappers, generic Pydantic validation, generic retrieval utilities, citation formatting |
| B — reusable after adaptation | Chroma integration (if temporarily kept), hybrid retrieval, reranking, context assembly, guardrail architecture, model-provider adapters, RAG API structure, evaluation pipelines |
| C — rebuild | Medical schemas, patient/doctor entities, medical permissions, clinical workflows, medical terminology assumptions, EMR business logic, medical prompts |

## Per-component audit record (copy per component)
```
Component: <module path>            Status: implemented | tested | partial | planned | unused
Purpose:                          Public interface:
Dependencies (python/system/model weights):
Medical-specific coupling (where, how deep):
Tests present? pass/fail:         Licenses of dependencies:
Target YOURGUILTY module:         Required refactoring:
Security relevance (does it assume a single tenant/user?):
Decision: A | B | C | drop         Notes:
```

## Audit results
| Component | Status | Category | Target module | Notes |
|---|---|---|---|---|
| _to be filled_ | | | | |

## Verification checklist
- [ ] Every listed technology confirmed installed/used or marked planned/unused
- [ ] Test suite run; failures recorded
- [ ] No component classified without reading its code and tests
- [ ] No claims about EMR security properties without evidence
