# TASK-RAG-004: Scoped lexical index (BM25 or Qdrant sparse)

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Keyword retrieval with identical scoping rules.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-003](../phase-04-rag/TASK-RAG-003-qdrant-setup-and-scoped-collection-manager.md)

## Implementation Steps
1. Choose implementation by prototype
2. Index exact names/dates/exhibit numbers
3. Share ScopeManager rules

## Expected Files / Modules
backend/yourguilty/case_intelligence/index/lexical.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Exact tokens (e.g., 21:30, Exhibit P-4) retrievable
- [x] Scoped identically to dense

## Testing Requirements
Lexical leak test + exact-match tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Scoped BM25-style lexical retrieval using Qdrant named sparse vectors (`lexical`, `models.Modifier.IDF`) **inside the existing per-scope Qdrant collections** (`ADR-021`), keeping dense vectors unnamed for full backward compatibility with `RAG-003` and avoiding duplicate collections or new dependencies.

Implementation choice: Qdrant sparse (`Modifier.IDF`) + deterministic BLAKE2b-32 exact-token encoder over separate `lex_` collections or ephemeral in-memory BM25. Verified live on Qdrant `v1.20.3` and in `:memory:` mode.

Modules changed / added:
- Added `backend/yourguilty/case_intelligence/index/lexical.py` — `SPARSE_VECTOR_NAME`, `LEXICAL_ENCODER_VERSION`, `tokenize_exact()`, `token_to_sparse_index()`, `encode_sparse_lexical()`, `validate_lexical_query()`. Uses a single-pass regex alternation so compound tokens (`21:30`, `P-4`, `FIR-104/2025`, `2026-12-16`, `s.302`, `IPC-302`) stay intact and are not diluted into numeric fragments.
- Updated `backend/yourguilty/case_intelligence/index/qdrant_index.py` — added `enable_lexical: bool = True`, `lexical_enabled` property, `sparse_vectors_config` with `Modifier.IDF`, dual unnamed-dense + named-sparse `upsert()`, `search_lexical()` reusing `build_scope_filter` and `_hit_from_point`, sparse config verification (`CollectionMetadataError` on legacy dense-only collections), and dict dense-vector extraction in `_record_from_point` so `scroll()` / `copy_on_disclosure()` handle both dense-only and dual collections.
- Updated `backend/yourguilty/case_intelligence/index/__init__.py` — exported lexical public symbols.
- Added `backend/tests/test_rag_lexical.py` — 25 tests covering exact-token preservation, Unicode/case normalization, deterministic uint32 hashing, sublinear TF, exact-match ranking, single-collection layout, API signature scoping, two-principal leak isolation, empty-allowed/blank-query short-circuits, invalid inputs/limits, rogue-row post-check drops, audited `copy_on_disclosure`, and legacy dense-only refusal.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 110 files, 422 dependencies. Contracts: 6 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `462 passed, 4 skipped, 1 warning in 27.91s` (4 skips are opt-in live Postgres role tests when `RUN_POSTGRES_PRIVILEGE_TESTS=1` is unset)
- Live Qdrant `v1.20.3` lexical smoke/leak script against `http://127.0.0.1:6333` (`create_payload_indexes=True`, `21:30` exact match excludes `21:00`, `Exhibit P-4` ranks `chk_a` first, `FIR-104/2025` exact match excludes `FIR-202/2025`, two-principal canary isolation, empty-allowed short-circuit, `copy_on_disclosure`, cleanup) → `LIVE_LEXICAL_SMOKE=OK`, `LEFTOVERS= []` (exit 0)

Acceptance criteria:
- [x] Exact tokens (e.g., `21:30`, `Exhibit P-4`) retrievable (single-pass tokenizer keeps compound identifiers intact; verified in unit tests and live Qdrant `v1.20.3`).
- [x] Scoped identically to dense (`search_lexical` requires `ScopeKey` + `allowed_evidence_ids`, shares `build_scope_filter` and `_hit_from_point` post-checks, and copies via `ScopeManager.copy_on_disclosure`).

Deviations from spec:
- Reuses `QdrantIndex` with additive `enable_lexical=True` rather than introducing a separate `LexicalIndex` collection wrapper, preventing collection duplication per scope.

Open issues / follow-ups:
- Hybrid dense + sparse RRF fusion is deferred to `TASK-RAG-006`.
- `TASK-RAG-004` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
