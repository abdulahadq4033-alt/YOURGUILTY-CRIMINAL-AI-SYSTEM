# Task Dependency Graph

Derived mechanically from the task files (`Dependencies` sections). Phase-level view first, then critical task chains.

## Phase level (edges = at least one task-level dependency)

```mermaid
flowchart TD
  P00["00 repository-audit"]
  P01["01 foundation"]
  P02["02 database"]
  P03["03 evidence-ingestion"]
  P04["04 rag"]
  P05["05 truth-engine"]
  P06["06 agent-harness"]
  P07["07 governance"]
  P08["08 orchestration"]
  P09["09 specialist-agents"]
  P10["10 trial-integration"]
  P11["11 frontend"]
  P12["12 courtroom-presentation"]
  P13["13 testing-and-hardening"]
  P00 --> P01
  P01 --> P02
  P01 --> P03
  P02 --> P03
  P00 --> P04
  P01 --> P04
  P02 --> P04
  P03 --> P04
  P05 --> P04
  P06 --> P04
  P01 --> P05
  P02 --> P05
  P06 --> P05
  P00 --> P06
  P01 --> P06
  P02 --> P06
  P01 --> P07
  P02 --> P07
  P04 --> P07
  P05 --> P07
  P06 --> P07
  P02 --> P08
  P07 --> P08
  P04 --> P09
  P05 --> P09
  P06 --> P09
  P07 --> P09
  P08 --> P09
  P01 --> P10
  P05 --> P10
  P06 --> P10
  P08 --> P10
  P09 --> P10
  P10 --> P11
  P08 --> P12
  P11 --> P12
  P01 --> P13
  P03 --> P13
  P04 --> P13
  P06 --> P13
  P07 --> P13
  P08 --> P13
  P09 --> P13
  P10 --> P13
```

## Strict prerequisites (cross-cutting)

- TASK-DB-008 (PermissionService) gates: RAG-008, HAR-007..009, GOV-004, ING-009, ORC-004.
- TASK-GOV-009 (Authorized Executor) gates all orchestration (ORC-001/002).
- TASK-TRU-007 (golden case published) gates agent evaluation, RAG-019, EMR-015.
- TASK-HAR-006 (structured output engine) gates all LLM-calling features (RAG-009/016, TRU-008/013, GOV-007, AGT-006).

## Parallel groups
- After DB-004/DB-005: ING-001..009, TRU-001..007, HAR-001..012 can proceed in parallel.
- FE-001..005 can start once TRL-003 exists (or earlier against recorded events from ORC-002/ORC-012).
- TST-003 starts after GOV-011; TST-005 after ORC-011.
- AGT-001..005/008/009 are independent of each other once their shared dependencies complete.

## Critical path to MVP gate G4
```mermaid
flowchart LR
  FND-001-->FND-007-->DB-001-->DB-004-->DB-008-->GOV-009-->ORC-011-->AGT-001-->TRL-001
  DB-007-->TRU-002-->TRU-007-->AGT-004
  HAR-006-->HAR-014-->AGT-001
  RAG-008-->RAG-014-->AGT-002
```
