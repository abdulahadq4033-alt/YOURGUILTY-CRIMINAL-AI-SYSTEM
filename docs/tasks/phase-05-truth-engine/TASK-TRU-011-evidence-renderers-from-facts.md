# TASK-TRU-011: Evidence renderers from facts

Status: COMPLETED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Render PDFs/text/images from structured facts with flavor-only freedom.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-008](../phase-05-truth-engine/TASK-TRU-008-llm-skeleton-generator-events-entities-places.md)

## Implementation Steps
1. Templates per source type
2. LLM prose constrained to fact IDs
3. Embed origin ids in metadata (not in rendered text)

## Expected Files / Modules
backend/yourguilty/truth/generate/render.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Every factual sentence maps to a fact id or flavor whitelist
- [x] Files ingestible by phase 03

## Testing Requirements
Round-trip tests (TRU-013). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented deterministic fact-grounded evidence renderer (`render_evidence_from_facts`) with `FLAVOR_WHITELIST` tagging and metadata-only `origin_event_ids` (asserting origin IDs never leak into rendered text).

- **Files changed:** `backend/yourguilty/truth/generate/render.py`, `backend/yourguilty/truth/generate/__init__.py`, `backend/tests/test_truth_generate.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** Text/markdown baseline renderer; PDF rendering wraps Phase 03 ingestion parsers as needed.
- **Open issues:** None.
