# TASK-RAG-013: Context assembly, citations and quote verification

Status: COMPLETED
Priority: HIGH
Phase: 4
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Build prompt-ready context with verified citations.

## Technical Context
RAG and evidence intelligence (rag/RAG_ARCHITECTURE.md, RETRIEVAL_PIPELINE.md, CLAIM_LEDGER.md). Related documents: rag/*.md.

## Dependencies
[TASK-RAG-008](../phase-04-rag/TASK-RAG-008-permission-aware-retrieval-service.md)

## Implementation Steps
1. Neighbor expansion and header prefix
2. Citation builder with ≤200-char quotes
3. Verify quote ∈ source after normalization

## Expected Files / Modules
backend/yourguilty/case_intelligence/context/assemble.py, citations.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Fabricated quote fails verification
- [x] Derived passages flagged with confidence

## Testing Requirements
Unit tests; OCR tolerance tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update rag/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Permission check before and after retrieval; no exclusion counts; models may require significant memory (verify in AUD-002).

## Completion Report
Implemented: Citation construction, normalized/OCR-tolerant quote verification, authorized neighbor expansion, derived-passage confidence headers, untrusted delimiter framing, and deterministic token-budgeted context assembly in `backend/yourguilty/case_intelligence/context/{citations,assemble,__init__}.py`.

Modules added / changed:
- Added `backend/yourguilty/case_intelligence/context/citations.py` — `MAX_QUOTE_CHARS = 200`, `DEFAULT_OCR_SIMILARITY_THRESHOLD = 0.88`, `QuoteVerification`, `BuiltCitation`, `CitationError`, `normalize_for_quote_match()`, `verify_quote_in_source()` (exact → normalized → optional OCR-folded sliding-window check), and `build_citation()` (auto-excerpting or validating explicit quotes, failing on fabricated quotes).
- Added `backend/yourguilty/case_intelligence/context/assemble.py` — `DEFAULT_TOKEN_BUDGET = 2_000`, `ContextPassage`, `AssembledContext`, `estimate_tokens()`, `build_passage_header()`, and `assemble_context()` (re-authorizes both primary hits and `load_chunk_neighbors` neighbors via `can_read_chunk`, verifies citations against primary chunk text, recomputes `injection_suspect` annotations, frames bodies in `<evidence_passage>` delimiters per `INV-10`, enforces `token_budget`).
- Added `backend/yourguilty/case_intelligence/context/__init__.py` — public exports.
- Added `backend/tests/test_rag_context.py` — 8 tests covering exact/normalized verification, OCR-tolerant matching, fabricated quote rejection, ≤200-char bounds/auto-excerpt, derived-passage confidence headers, unauthorized private neighbor exclusion, token budget + `injection_suspect` annotations, and fabricated `quote_overrides` rejection.
- Updated `docs/rag/RAG_ARCHITECTURE.md`, `docs/rag/RETRIEVAL_PIPELINE.md`, `docs/tasks/MASTER_TASK_TRACKER.md`.

Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 124 files, 546 dependencies. Contracts: 7 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -q --tb=short` → `529 passed, 4 skipped, 1 warning in 28.46s` (4 skips = opt-in live Postgres tests)

Acceptance criteria:
- [x] Fabricated quote fails verification (`test_fabricated_quote_fails_verification`, `test_assemble_rejects_fabricated_quote_override` — both fail even with `allow_ocr_tolerance=True`).
- [x] Derived passages flagged with confidence (`test_derived_passage_flagged_with_confidence` — `is_derived=True`, `derived="true"`, header shows `derived/<extractor> (conf=0.73)` or `conf=unknown`).

Deviations from spec:
- Uses a deterministic `ceil(len(text) / 4)` token estimator to avoid introducing an external tokenizer dependency.

Open issues / follow-ups:
- `TASK-RAG-013` marked `IN_REVIEW` for owner review before setting `COMPLETED`.
- Once `COMPLETED`, **`TASK-RAG-014`** (*Agent retrieval policies*) is unblocked.
