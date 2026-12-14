# TASK-FND-007: Domain package: identifiers, enums and base models

Status: COMPLETED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Shared pure types: typed IDs, Phase, Role, ActionType, MediaType, AccessLabel, Locator, TimeSet, Provenance.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md)

## Implementation Steps
1. Implement ID helpers with prefixes
2. Implement enums and Pydantic base models per docs
3. Forbid I/O in the domain package

## Expected Files / Modules
backend/yourguilty/domain/*.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Models match schemas in docs (rag/EVIDENCE_PROVENANCE.md, governance docs)
- [x] domain imports nothing from other packages

## Testing Requirements
Unit tests for validation and serialization. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
Implemented: Created pure, I/O-free domain types in `backend/yourguilty/domain/`: typed prefixed IDs and `make_id` (`ids.py`), core enums (`enums.py`), and immutable value models including `Locator`, `EvidenceRef`, `ClaimRef`, `TimeValue`, `ExtractedTime`, `TimeSet`, `ClockOffsetHypothesis`, `Provenance`, `AccessLabel` with `INV-05` `restrict()` intersection, and `PresentationHints` (`models.py`), plus unit and AST purity tests in `backend/tests/test_domain.py`.
Files changed:
- Added `backend/yourguilty/domain/ids.py`, `backend/yourguilty/domain/enums.py`, `backend/yourguilty/domain/models.py`, `backend/tests/test_domain.py`
- Updated `backend/yourguilty/domain/__init__.py`
- Updated `docs/tasks/phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md` (`Status: COMPLETED`, Acceptance Criteria, Completion Report)
- Updated `docs/tasks/MASTER_TASK_TRACKER.md` (`TASK-FND-007` → `COMPLETED`, Phase 01 Completed → `5`)
Tests run:
- `uv --directory backend run --no-sync ruff check .` → `All checks passed!` (exit 0)
- `uv --directory backend run --no-sync lint-imports --no-cache` → `Analyzed 45 files, 50 dependencies. Contracts: 5 kept, 0 broken.` (exit 0)
- `uv --directory backend run --no-sync pytest -v` → `49 passed in 17.45s` (7 domain tests + 2 logging tests + 7 API tests + 10 config tests + 6 boundary tests + 17 smoke tests)
Acceptance criteria:
- [x] Models match schemas in docs (`rag/EVIDENCE_PROVENANCE.md`, `governance/VALIDATION_PIPELINE.md`, `governance/AGENT_PERMISSIONS.md`, `frontend/EVENT_CONTRACTS.md`, `orchestration/TRIAL_ORCHESTRATOR.md`).
- [x] `domain` imports nothing from other packages (verified by `import-linter` contracts `domain-purity` and `domain-no-io`, plus AST purity test in `test_domain.py`).
Deviations from spec:
- None.
Open issues / follow-ups:
- None. Proceeding to `TASK-FND-005`.
