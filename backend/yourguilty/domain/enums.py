"""Shared domain enums aligned with architecture, orchestration, and presentation docs."""

from __future__ import annotations

from enum import StrEnum


class Phase(StrEnum):
    """Deterministic Trial Orchestrator phases (TRIAL_ORCHESTRATOR.md)."""

    CASE_READY = "CASE_READY"
    PRETRIAL_INVESTIGATION = "PRETRIAL_INVESTIGATION"
    SUSPECT_INTERVIEW = "SUSPECT_INTERVIEW"
    OPENING_STATEMENTS = "OPENING_STATEMENTS"
    PROSECUTION_CASE = "PROSECUTION_CASE"
    DEFENSE_CASE = "DEFENSE_CASE"
    CLOSING_ARGUMENTS = "CLOSING_ARGUMENTS"
    JURY_INDEPENDENT_VOTE = "JURY_INDEPENDENT_VOTE"
    JURY_DELIBERATION = "JURY_DELIBERATION"
    JUDICIAL_DECISION = "JUDICIAL_DECISION"
    VERDICT_REPORT = "VERDICT_REPORT"
    PAUSED = "PAUSED"


class Role(StrEnum):
    """Specialist courtroom agent roles (AGENT_ARCHITECTURE.md)."""

    JUDGE = "judge"
    PROSECUTOR = "prosecutor"
    DEFENSE = "defense"
    DETECTIVE = "detective"
    WITNESS = "witness"
    SUSPECT = "suspect"
    JUROR = "juror"


class PrincipalKind(StrEnum):
    """Actor classification for PermissionService (README.md, AGENT_PERMISSIONS.md)."""

    AGENT = "agent"
    SPECTATOR = "spectator"
    SYSTEM = "system"


class ActionType(StrEnum):
    """Validated agent action union discriminators (VALIDATION_PIPELINE.md)."""

    PRESENT_ARGUMENT = "present_argument"
    QUESTION_WITNESS = "question_witness"
    GIVE_TESTIMONY = "give_testimony"
    SUBMIT_EVIDENCE = "submit_evidence"
    RAISE_OBJECTION = "raise_objection"
    RESPOND_TO_OBJECTION = "respond_to_objection"
    RULE_ON_OBJECTION = "rule_on_objection"
    RULE_ON_ADMISSIBILITY = "rule_on_admissibility"
    REQUEST_DISCLOSURE = "request_disclosure"
    CHALLENGE_CLAIM = "challenge_claim"
    SUBMIT_CLOSING_ARGUMENT = "submit_closing_argument"
    CAST_VERDICT_VOTE = "cast_verdict_vote"
    DELIVER_VERDICT = "deliver_verdict"
    ISSUE_COURT_ORDER = "issue_court_order"
    SUBMIT_INVESTIGATION_REPORT = "submit_investigation_report"
    REQUEST_PHASE_CHANGE = "request_phase_change"
    PASS = "pass"


class MediaType(StrEnum):
    """Supported evidence media types (EVIDENCE_INGESTION.md)."""

    PDF = "pdf"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    TEXT = "text"


class SourceKind(StrEnum):
    """Whether an artifact comes from original evidence or derived extraction."""

    ORIGINAL = "original"
    DERIVED = "derived"


class ExtractionStatus(StrEnum):
    """Chunk/observation extraction confidence state."""

    OK = "ok"
    LOW_CONFIDENCE = "low_confidence"
    FAILED = "failed"


class AdmissionStatus(StrEnum):
    """Evidence procedural workflow states (TRIAL_LIFECYCLE.md)."""

    REGISTERED = "registered"
    GRANTED_PRIVATE = "granted_private"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ADMITTED = "admitted"
    EXCLUDED = "excluded"


class ClaimStatus(StrEnum):
    """Lifecycle state of a recorded claim in the Claim Ledger."""

    ASSERTED = "asserted"
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNPROVEN = "unproven"


class ClaimRelation(StrEnum):
    """How a piece of evidence relates to a claim (DATA_MODEL.md)."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONTEXT = "context"


class ClaimAssessment(StrEnum):
    """Producer of a claim-evidence link assessment."""

    RULE = "rule"
    LLM = "llm"


class Channel(StrEnum):
    """Trial event visibility channels (MASTER_ARCHITECTURE.md §5)."""

    PUBLIC = "public"
    PRIVATE = "private"
    RECORD = "record"


class AccessScopeKind(StrEnum):
    """Scope granularity for AccessLabel propagation (AGENT_PERMISSIONS.md)."""

    PRINCIPALS = "principals"
    RECORD = "record"
    PUBLIC = "public"


class ProvenanceProducer(StrEnum):
    """Originator kind for a provenance record (EVIDENCE_PROVENANCE.md)."""

    UPLOAD = "upload"
    TRUTH_ENGINE = "truth_engine"
    EXTRACTOR = "extractor"
    AGENT = "agent"
    RULE = "rule"


class TimePrecision(StrEnum):
    """Granularity of an extracted or observed timestamp."""

    SECOND = "second"
    MINUTE = "minute"
    HOUR = "hour"
    DAY = "day"


class Emotion(StrEnum):
    """Closed semantic emotion set (EVENT_CONTRACTS.md)."""

    NEUTRAL = "neutral"
    CONFIDENT = "confident"
    NERVOUS = "nervous"
    ANGRY = "angry"
    SHOCKED = "shocked"
    SAD = "sad"
    SMUG = "smug"
    CONFUSED = "confused"


class Gesture(StrEnum):
    """Closed semantic gesture set (EVENT_CONTRACTS.md)."""

    NONE = "none"
    POINT = "point"
    SLAM = "slam"
    SHRUG = "shrug"
    HANDSUP = "handsup"
    LOOKDOWN = "lookdown"


class CameraHint(StrEnum):
    """Closed semantic camera hint set (EVENT_CONTRACTS.md)."""

    NONE = "none"
    FOCUS_SPEAKER = "focus_speaker"
    WIDE = "wide"
    SHAKE = "shake"


class ObjectionGround(StrEnum):
    """Permitted procedural objection grounds (VALIDATION_PIPELINE.md)."""

    LEADING = "leading"
    HEARSAY = "hearsay"
    RELEVANCE = "relevance"
    SPECULATION = "speculation"
    BADGERING = "badgering"
    ASKED_ANSWERED = "asked_answered"
    FOUNDATION = "foundation"
    OTHER = "other"


class RulingOutcome(StrEnum):
    """Judge ruling outcomes on objections."""

    SUSTAINED = "sustained"
    OVERRULED = "overruled"


class Vote(StrEnum):
    """Jury / judicial verdict choices."""

    GUILTY = "guilty"
    NOT_GUILTY = "not_guilty"


class JuryMode(StrEnum):
    """Jury binding mode (ADR-011)."""

    ADVISORY = "advisory"
    BINDING = "binding"


class RetentionClass(StrEnum):
    """Retention bucket for model-call audit metadata and raw cassettes."""

    EPHEMERAL = "ephemeral"
    STANDARD = "standard"
    EXTENDED = "extended"


class IngestionStage(StrEnum):
    """Ordered evidence-ingestion stages executed as background jobs."""

    EXTRACT = "extract"
    CHUNK = "chunk"
    INDEX = "index"


class IngestionJobStatus(StrEnum):
    """Execution state of one ingestion job."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
