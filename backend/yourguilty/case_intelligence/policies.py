"""Role-bound agent retrieval policies and policy-enforced execution (RAG-014).

Implements the six canonical policies defined in ``docs/rag/RAG_ARCHITECTURE.md``:
- ``controlled_record`` (Judge): ``record`` + ``judge_review`` only; **no private scopes**.
- ``adversarial_heavy`` (Prosecutor): ``record`` + own ``private``.
- ``adversarial_contradiction`` (Defense): ``record`` + own ``private``.
- ``investigation_full`` (Detective): own ``private`` (assigned material).
- ``restricted_self`` (Witness, Suspect): own ``private`` only; no case-wide search.
- ``record_only`` (Juror): ``record`` (admitted exhibits + transcript) only.

``AgentPolicyRegistry`` in Phase 07 (``GOV-003``) does not exist yet;
:meth:`RetrievalPolicyRegistry.export_config` exports a deterministic JSON-safe
policy map ready for registration when ``GOV-003`` is implemented.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from sqlalchemy.orm import Session

from yourguilty.case_intelligence.context import AssembledContext, assemble_context
from yourguilty.case_intelligence.index import ScopeKind
from yourguilty.case_intelligence.retrieval import (
    ClaimQuery,
    ClaimRetriever,
    PermissionAwareRetrievalService,
    RetrievalHit,
    RetrievalRequest,
    TemporalRetriever,
    TimeWindow,
)
from yourguilty.domain.enums import PrincipalKind, Role
from yourguilty.permissions.service import PermissionService


class PolicyViolationError(ValueError):
    """Caller requested a retrieval policy or technique forbidden for their role."""


class RetrievalPolicyName(StrEnum):
    """Canonical retrieval policy names (RAG_ARCHITECTURE.md)."""

    CONTROLLED_RECORD = "controlled_record"
    ADVERSARIAL_HEAVY = "adversarial_heavy"
    ADVERSARIAL_CONTRADICTION = "adversarial_contradiction"
    INVESTIGATION_FULL = "investigation_full"
    RESTRICTED_SELF = "restricted_self"
    RECORD_ONLY = "record_only"


@dataclass(frozen=True, slots=True)
class RetrievalBudget:
    """Hard per-turn retrieval budget enforced by a policy."""

    max_rounds: int
    top_k: int
    candidate_limit: int
    token_budget: int
    allow_rerank: bool


@dataclass(frozen=True, slots=True)
class RetrievalPolicy:
    """Immutable binding of scopes, techniques, and budgets for courtroom roles."""

    name: RetrievalPolicyName
    roles: frozenset[Role]
    allowed_scope_kinds: frozenset[ScopeKind]
    allowed_intents: frozenset[str]
    allow_multi_query: bool
    allow_temporal: bool
    allow_claim_retrieval: bool
    budget: RetrievalBudget

    def allows_scope_key(self, scope_key: str) -> bool:
        """Return whether a payload ``scope_key`` falls inside this policy."""
        if scope_key == ScopeKind.RECORD.value:
            return ScopeKind.RECORD in self.allowed_scope_kinds
        if scope_key == ScopeKind.JUDGE_REVIEW.value:
            return ScopeKind.JUDGE_REVIEW in self.allowed_scope_kinds
        if scope_key.startswith("private:"):
            return ScopeKind.PRIVATE in self.allowed_scope_kinds
        return False

    def to_config(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot for ``AgentPolicyRegistry`` (GOV-003)."""
        return {
            "name": self.name.value,
            "roles": sorted(role.value for role in self.roles),
            "allowed_scope_kinds": sorted(kind.value for kind in self.allowed_scope_kinds),
            "allowed_intents": sorted(self.allowed_intents),
            "allow_multi_query": self.allow_multi_query,
            "allow_temporal": self.allow_temporal,
            "allow_claim_retrieval": self.allow_claim_retrieval,
            "budget": {
                "max_rounds": self.budget.max_rounds,
                "top_k": self.budget.top_k,
                "candidate_limit": self.budget.candidate_limit,
                "token_budget": self.budget.token_budget,
                "allow_rerank": self.budget.allow_rerank,
            },
        }


DEFAULT_RETRIEVAL_POLICIES: dict[RetrievalPolicyName, RetrievalPolicy] = {
    RetrievalPolicyName.CONTROLLED_RECORD: RetrievalPolicy(
        name=RetrievalPolicyName.CONTROLLED_RECORD,
        roles=frozenset({Role.JUDGE}),
        # Judge may inspect record + submitted items pending review, NEVER private scopes.
        allowed_scope_kinds=frozenset({ScopeKind.RECORD, ScopeKind.JUDGE_REVIEW}),
        allowed_intents=frozenset({"general"}),
        allow_multi_query=False,
        allow_temporal=False,
        allow_claim_retrieval=False,
        budget=RetrievalBudget(
            max_rounds=2,
            top_k=8,
            candidate_limit=50,
            token_budget=2_000,
            allow_rerank=True,
        ),
    ),
    RetrievalPolicyName.ADVERSARIAL_HEAVY: RetrievalPolicy(
        name=RetrievalPolicyName.ADVERSARIAL_HEAVY,
        roles=frozenset({Role.PROSECUTOR}),
        allowed_scope_kinds=frozenset({ScopeKind.RECORD, ScopeKind.PRIVATE}),
        allowed_intents=frozenset({"general", "support", "contradict", "contextualize"}),
        allow_multi_query=True,
        allow_temporal=True,
        allow_claim_retrieval=True,
        budget=RetrievalBudget(
            max_rounds=3,
            top_k=8,
            candidate_limit=50,
            token_budget=2_400,
            allow_rerank=True,
        ),
    ),
    RetrievalPolicyName.ADVERSARIAL_CONTRADICTION: RetrievalPolicy(
        name=RetrievalPolicyName.ADVERSARIAL_CONTRADICTION,
        roles=frozenset({Role.DEFENSE}),
        allowed_scope_kinds=frozenset({ScopeKind.RECORD, ScopeKind.PRIVATE}),
        allowed_intents=frozenset({"general", "contradict", "support", "contextualize"}),
        allow_multi_query=True,
        allow_temporal=True,
        allow_claim_retrieval=True,
        budget=RetrievalBudget(
            max_rounds=3,
            top_k=8,
            candidate_limit=50,
            token_budget=2_400,
            allow_rerank=True,
        ),
    ),
    RetrievalPolicyName.INVESTIGATION_FULL: RetrievalPolicy(
        name=RetrievalPolicyName.INVESTIGATION_FULL,
        roles=frozenset({Role.DETECTIVE}),
        allowed_scope_kinds=frozenset({ScopeKind.PRIVATE}),
        allowed_intents=frozenset({"general", "support", "contradict", "contextualize"}),
        allow_multi_query=True,
        allow_temporal=True,
        allow_claim_retrieval=True,
        budget=RetrievalBudget(
            max_rounds=3,
            top_k=12,
            candidate_limit=60,
            token_budget=3_000,
            allow_rerank=True,
        ),
    ),
    RetrievalPolicyName.RESTRICTED_SELF: RetrievalPolicy(
        name=RetrievalPolicyName.RESTRICTED_SELF,
        roles=frozenset({Role.WITNESS, Role.SUSPECT}),
        # Witnesses and suspects search only their own tiny private index; no case-wide search.
        allowed_scope_kinds=frozenset({ScopeKind.PRIVATE}),
        allowed_intents=frozenset({"general"}),
        allow_multi_query=False,
        allow_temporal=False,
        allow_claim_retrieval=False,
        budget=RetrievalBudget(
            max_rounds=1,
            top_k=4,
            candidate_limit=12,
            token_budget=800,
            allow_rerank=False,
        ),
    ),
    RetrievalPolicyName.RECORD_ONLY: RetrievalPolicy(
        name=RetrievalPolicyName.RECORD_ONLY,
        roles=frozenset({Role.JUROR}),
        allowed_scope_kinds=frozenset({ScopeKind.RECORD}),
        allowed_intents=frozenset({"general"}),
        allow_multi_query=False,
        allow_temporal=False,
        allow_claim_retrieval=False,
        budget=RetrievalBudget(
            max_rounds=2,
            top_k=8,
            candidate_limit=50,
            token_budget=2_000,
            allow_rerank=True,
        ),
    ),
}


class RetrievalPolicyRegistry:
    """Deterministic lookup and config-export registry for retrieval policies."""

    def __init__(
        self,
        policies: Mapping[RetrievalPolicyName, RetrievalPolicy] | None = None,
    ) -> None:
        source = DEFAULT_RETRIEVAL_POLICIES if policies is None else dict(policies)
        self._by_name: dict[RetrievalPolicyName, RetrievalPolicy] = dict(source)
        self._by_role: dict[Role, RetrievalPolicy] = {}
        for policy in self._by_name.values():
            for role in policy.roles:
                if role in self._by_role:
                    raise ValueError(f"role {role.value!r} mapped to multiple retrieval policies")
                self._by_role[role] = policy

    def get(self, name: RetrievalPolicyName | str) -> RetrievalPolicy:
        """Return a policy by name or raise ``KeyError``."""
        key = name if isinstance(name, RetrievalPolicyName) else RetrievalPolicyName(name)
        return self._by_name[key]

    def for_role(self, role: Role) -> RetrievalPolicy:
        """Return the authoritative policy bound to *role*."""
        policy = self._by_role.get(role)
        if policy is None:
            raise PolicyViolationError(f"no retrieval policy registered for role {role.value!r}")
        return policy

    def export_config(self) -> dict[str, dict[str, Any]]:
        """Export every policy as a deterministic JSON-safe dictionary."""
        return {
            name.value: self._by_name[name].to_config()
            for name in sorted(self._by_name, key=lambda n: n.value)
        }


def _hit_allowed_by_policy(
    hit: RetrievalHit,
    policy: RetrievalPolicy,
    principal_id: str,
) -> bool:
    """Enforce policy scope boundaries (e.g. Judge no private; Witness own private only)."""
    scope_key = hit.payload.get("scope_key")
    if not isinstance(scope_key, str):
        return False
    if not policy.allows_scope_key(scope_key):
        return False
    if scope_key.startswith("private:") and scope_key != f"private:{principal_id}":
        return False
    return True


class PolicyEnforcedRetriever:
    """Execute retrieval + context assembly strictly within a role's policy."""

    def __init__(
        self,
        permissions: PermissionService,
        retrieval_service: PermissionAwareRetrievalService,
        *,
        registry: RetrievalPolicyRegistry | None = None,
        claim_retriever: ClaimRetriever | None = None,
        temporal_retriever: TemporalRetriever | None = None,
    ) -> None:
        if not isinstance(permissions, PermissionService):
            raise TypeError("permissions must be a PermissionService")
        if not isinstance(retrieval_service, PermissionAwareRetrievalService):
            raise TypeError("retrieval_service must be a PermissionAwareRetrievalService")
        self._permissions = permissions
        self._service = retrieval_service
        self._registry = registry or RetrievalPolicyRegistry()
        self._claim = claim_retriever
        self._temporal = temporal_retriever

    def retrieve_context(
        self,
        *,
        principal_id: str,
        trial_id: str,
        case_id: str,
        query: str,
        requested_policy: RetrievalPolicyName | None = None,
        claim: ClaimQuery | None = None,
        time_window: TimeWindow | None = None,
        query_vector: Sequence[float] | None = None,
        top_k: int | None = None,
        token_budget: int | None = None,
        session: Session | None = None,
        titles_by_evidence: Mapping[str, str] | None = None,
    ) -> AssembledContext:
        """Resolve role policy, clamp budgets, filter scopes, and assemble verified context."""
        context = self._permissions.resolve_principal_context(principal_id, trial_id)
        if (
            context is None
            or context.case_id != case_id
            or context.kind is PrincipalKind.SPECTATOR
            or context.role is None
        ):
            return AssembledContext(
                passages=(),
                formatted_text="",
                estimated_tokens=0,
                token_budget=0,
                truncated=False,
            )

        policy = self._registry.for_role(context.role)
        if requested_policy is not None and requested_policy != policy.name:
            raise PolicyViolationError(
                f"role {context.role.value!r} cannot use policy {requested_policy.value!r}; "
                f"required {policy.name.value!r}"
            )

        effective_top_k = (
            min(top_k, policy.budget.top_k) if top_k is not None else policy.budget.top_k
        )
        effective_budget = (
            min(token_budget, policy.budget.token_budget)
            if token_budget is not None
            else policy.budget.token_budget
        )
        effective_candidates = max(effective_top_k, policy.budget.candidate_limit)

        hits: list[RetrievalHit]
        if claim is not None:
            if not policy.allow_claim_retrieval or claim.intent not in policy.allowed_intents:
                raise PolicyViolationError(
                    f"policy {policy.name.value!r} forbids claim retrieval intent "
                    f"{claim.intent!r}"
                )
            if self._claim is None:
                raise PolicyViolationError("claim_retriever is not configured")
            c_resp = self._claim.retrieve(
                principal_id=principal_id,
                trial_id=trial_id,
                case_id=case_id,
                claim=claim,
                purpose=policy.name.value,
                top_k=effective_candidates,
                candidate_limit=effective_candidates,
                query_vector=query_vector,
                use_reranker=policy.budget.allow_rerank,
            )
            hits = [item.hit for item in c_resp.hits]
        elif time_window is not None:
            if not policy.allow_temporal:
                raise PolicyViolationError(
                    f"policy {policy.name.value!r} forbids temporal retrieval"
                )
            if self._temporal is None:
                raise PolicyViolationError("temporal_retriever is not configured")
            t_resp = self._temporal.retrieve(
                RetrievalRequest(
                    principal_id=principal_id,
                    trial_id=trial_id,
                    case_id=case_id,
                    query=query,
                    purpose=policy.name.value,
                    top_k=effective_candidates,
                    candidate_limit=effective_candidates,
                    use_reranker=policy.budget.allow_rerank,
                ),
                window=time_window,
                query_vector=query_vector,
            )
            hits = [item.hit for item in t_resp.hits]
        else:
            r_resp = self._service.retrieve(
                RetrievalRequest(
                    principal_id=principal_id,
                    trial_id=trial_id,
                    case_id=case_id,
                    query=query,
                    purpose=policy.name.value,
                    top_k=effective_candidates,
                    candidate_limit=effective_candidates,
                    use_reranker=policy.budget.allow_rerank,
                ),
                query_vector=query_vector,
            )
            hits = list(r_resp.hits)

        scoped_hits = [
            hit for hit in hits if _hit_allowed_by_policy(hit, policy, principal_id)
        ][:effective_top_k]

        return assemble_context(
            scoped_hits,
            token_budget=effective_budget,
            session=session,
            permissions=self._permissions,
            principal_id=principal_id,
            trial_id=trial_id,
            expand_neighbors=session is not None,
            titles_by_evidence=titles_by_evidence,
        )


__all__ = [
    "DEFAULT_RETRIEVAL_POLICIES",
    "PolicyEnforcedRetriever",
    "PolicyViolationError",
    "RetrievalBudget",
    "RetrievalPolicy",
    "RetrievalPolicyName",
    "RetrievalPolicyRegistry",
]
