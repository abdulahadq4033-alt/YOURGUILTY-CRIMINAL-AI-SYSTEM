# TASK-AUD-002: Verify hardware and toolchain baseline

Status: NOT_STARTED
Priority: HIGH
Phase: 0
Scope: MVP
Estimated Complexity: SMALL

## Objective
Measure what the dev machine can run (Python 3.12, Node, Docker, FFmpeg, Tesseract, GPU/VRAM, RAM, disk) and what BGE-M3, the reranker and a local LLM actually need.

## Technical Context
Environment/tooling verification; no application code. See DEVELOPMENT_ROADMAP.md phase 00 and integration/EMR_* docs. Related documents: OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md.

## Dependencies
[TASK-AUD-001](../phase-00-repository-audit/TASK-AUD-001-inventory-repository-and-development-tooling.md)

## Implementation Steps
1. Run version checks for each tool
2. Read model cards for BGE-M3 and BGE Reranker v2-M3 memory needs; mark unknowns
3. Test loading each model on CPU, and GPU if present, recording peak RAM/VRAM
4. Write docs/audit/ENVIRONMENT.md with a go/no-go table per component

## Expected Files / Modules
docs/audit/ENVIRONMENT.md
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Every tool has a verified version or MISSING
- [ ] Each model has measured memory and load time or UNVERIFIED with reason
- [ ] Recommendation for sequential vs concurrent model loading

## Testing Requirements
Reproducible command list included in the report. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update OPEN_SOURCE_REPOSITORIES.md, DATASETS_AND_KNOWLEDGE_SOURCES.md, integration/EMR_COMPONENT_AUDIT.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not install large dependencies, download datasets or modify the EMR repository.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
