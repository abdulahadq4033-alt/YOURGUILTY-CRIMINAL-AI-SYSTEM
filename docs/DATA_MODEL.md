# Data Model (initial, PostgreSQL)

Do not over-engineer: this is the MVP-oriented core. Types shown loosely; use SQLAlchemy/SQLModel + Alembic. IDs are UUIDv7/ULID strings with typed prefixes (`case_`, `ev_`, `doc_`, `chk_`, `clm_`, `evt_`). All tables have `created_at`; mutable ones `updated_at`.

## Boundary
Normal schema `public` (application role). Hidden truth in schema `truth` (role `truth_rw`; the application role has **no** privileges; the agent runtime never receives `TRUTH_DATABASE_URL`).

## ER overview
```mermaid
erDiagram
  USERS ||--o{ CASES : owns
  CASES ||--o{ CASE_CHARACTERS : has
  CASES ||--o{ AGENTS : has
  AGENTS ||--o{ AGENT_MEMORIES : keeps
  CASES ||--o{ EVIDENCE : contains
  EVIDENCE ||--o{ EVIDENCE_VERSIONS : versions
  EVIDENCE ||--o{ DOCUMENTS : stored_as
  DOCUMENTS ||--o{ EXTRACTED_CHUNKS : yields
  EVIDENCE ||--o{ EVIDENCE_GRANTS : visible_to
  EVIDENCE ||--o{ DISCLOSURE_EVENTS : disclosed_by
  EVIDENCE ||--o{ EVIDENCE_SUBMISSIONS : submitted_as
  EVIDENCE_SUBMISSIONS ||--o{ ADMISSIBILITY_DECISIONS : decided_by
  CASES ||--o{ CLAIMS : records
  CLAIMS ||--o{ CLAIM_EVIDENCE : linked
  CASES ||--o{ EVENTS_TIMELINE : timeline
  CASES ||--o{ TRIALS : runs
  TRIALS ||--o{ TRIAL_PHASES : has
  TRIALS ||--o{ TRIAL_TURNS : has
  TRIALS ||--o{ TRIAL_EVENTS : logs
  TRIAL_TURNS ||--o{ AGENT_ACTIONS : proposes
  AGENT_ACTIONS ||--o{ VALIDATION_RECORDS : validated
  TRIALS ||--o{ OBJECTIONS : has
  OBJECTIONS ||--o{ RULINGS : ruled
  TRIALS ||--o{ JURY_VOTES : has
  TRIALS ||--o{ DELIBERATION_RECORDS : has
  TRIALS ||--o| VERDICTS : ends
```

## Tables (key columns)
| Table | Key columns / notes |
|---|---|
| users | id, email, created_at |
| cases | id, owner_id, title, status, jurisdiction_profile, generator_version, seed, config JSONB (jury_mode, rules) |
| case_characters | id, case_id, role (witness/suspect/victim/…), public_profile JSONB (no secrets) |
| agents | id, case_id, role, character_id?, policy_id, model_profile |
| agent_memories | id, agent_id, kind (workspace/note/statement_summary), content, source_refs JSONB, label (inherited min-visibility) |
| evidence | id, case_id, kind, title, media_type, owner_principal_id, current_version_id, created_by |
| evidence_versions | id, evidence_id, sha256, file_uri, size, **timestamps: recorded_at, document_created_at, uploaded_at**, clock_offset_note |
| documents | id, evidence_version_id, page_count, parse_status, parser_name+version |
| extracted_chunks | id, document_id, chunk_index, text, locator JSONB (page / t_start / t_end / frame_ref), source_kind (original/derived), extractor, extractor_version, confidence, **extracted_ts**, embedding_ref |
| evidence_grants | id, evidence_id, principal_id, granted_by_event_id, revoked_at; unique(evidence_id, principal_id) — **authoritative ACL** |
| disclosure_events | id, evidence_id, to_principal_id, ruling_id?, trial_event_id, reason |
| evidence_submissions | id, evidence_id, submitted_by, trial_id, status (submitted/under_review/…) |
| admissibility_decisions | id, submission_id, decision (admitted/excluded), ruling_id, reasoning_ref |
| claims | id, case_id, trial_id?, speaker_principal_id, text, structured JSONB (subject,predicate,object,time,place), source_event_id, status (asserted/supported/contradicted/unproven), label |
| claim_evidence | claim_id, evidence_id, locator, relation (supports/contradicts/context), assessed_by (rule/llm), confidence |
| events_timeline | id, case_id, kind, t_original, t_displayed, t_confidence, source_ref — authorized/observed events only (truth timeline lives in `truth`) |
| trials | id, case_id, status, state_version, config snapshot, started_at |
| trial_phases | id, trial_id, phase, entered_at, exited_at |
| trial_turns | id, trial_id, phase, principal_id, turn_no, token, deadline |
| trial_events | id, trial_id, seq (monotonic), type, channel (public/private/record), principal_scope, payload JSONB, idempotency_key unique, prev_hash — **append-only** |
| agent_actions | id, turn_id, principal_id, action_type, payload JSONB, model_call_id, status |
| validation_records | id, action_id, stage, outcome, code, detail JSONB |
| objections / rulings | links to trial_events; ruling has outcome, grounds, cited_evidence |
| jury_votes | id, trial_id, juror_id, round (initial/final), vote, rationale JSONB with citations, committed_at |
| deliberation_records | id, trial_id, round, juror_id, statement_event_id |
| verdicts | id, trial_id, structured JSONB, explanation, cited_evidence, jury_mode |
| model_calls | id, principal_id, provider, model, prompt_hash, schema_name, latency_ms, tokens_in/out, cost_est, raw_ref |
| truth.* | truth_packages, true_events, belief_records, evidence_origins, reliability, planted_contradictions, publication_log (separate schema/role) |

## Indexes
`evidence_grants(principal_id, evidence_id)`; `extracted_chunks(document_id, chunk_index)`; `trial_events(trial_id, seq)`, `trial_events(idempotency_key)` unique; `claims(case_id, status)`; `claim_evidence(evidence_id)`; `trial_turns(trial_id, turn_no)`; GIN on `claims.structured` only if queried.

## Permission considerations
- Retrieval query path: PermissionService → `allowed_evidence_ids(principal, trial_phase)` computed from grants (+ admission for record principals) → passed to Qdrant/BM25 as filter **and** re-checked on returned rows (defense in depth).
- Derived rows (chunks, memories, claims, summaries) carry `label` = most restrictive source label; they are never more visible than their sources.
- RLS (row-level security) as additional safeguard: `UNDER EVALUATION` (TASK-DB-009).

## Versioning/provenance
Evidence is immutable per version (sha256). Derived chunks record extractor+version; re-extraction creates new rows with `supersedes_id`. Every row visible to agents can be traced to `evidence_version` + locator.
