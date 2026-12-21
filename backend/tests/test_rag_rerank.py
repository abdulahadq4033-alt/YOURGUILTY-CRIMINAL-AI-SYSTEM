"""Cross-encoder reranker interface, batching and latency tests (RAG-007)."""

from __future__ import annotations

import builtins

import pytest

from yourguilty.case_intelligence.index import point_id_for_chunk
from yourguilty.case_intelligence.retrieval import (
    BGEReranker,
    FusedHit,
    NoOpReranker,
    RerankBackendError,
    RerankBackendUnavailableError,
    RerankConfigurationError,
)


def _fused(chunk_id: str, evidence_id: str, text: str, score: float) -> FusedHit:
    return FusedHit(
        point_id=point_id_for_chunk(chunk_id),
        chunk_id=chunk_id,
        evidence_id=evidence_id,
        text=text,
        score=score,
        dense_rank=1,
        lexical_rank=1,
        dense_score=0.9,
        lexical_score=0.9,
        payload={
            "case_id": "case_a",
            "scope_key": "record",
            "chunk_id": chunk_id,
            "evidence_id": evidence_id,
            "text": text,
        },
    )


class _FakeModel:
    def __init__(self, score_map: dict[str, float]) -> None:
        self._score_map = score_map
        self.batches: list[list[list[str]]] = []

    def compute_score(self, pairs: list[list[str]], max_length: int = 512) -> list[float]:
        self.batches.append(pairs)
        return [self._score_map[pair[1]] for pair in pairs]


def test_reranker_reorders_candidates_and_records_latency() -> None:
    model = _FakeModel({"low": 0.1, "high": 0.95, "mid": 0.5})
    reranker = BGEReranker(
        device="cpu",
        batch_size=2,
        model_factory=lambda **_: model,
    )
    candidates = [
        _fused("chk_1", "ev_1", "low", 0.033),
        _fused("chk_2", "ev_2", "high", 0.016),
        _fused("chk_3", "ev_3", "mid", 0.025),
    ]

    result = reranker.rerank("who forced the door", candidates, top_k=2)

    assert result.applied is True
    assert result.latency_ms >= 0.0
    assert [h.chunk_id for h in result.hits] == ["chk_2", "chk_3"]
    assert result.hits[0].rerank_score == pytest.approx(0.95)
    assert result.hits[0].fused_score == pytest.approx(0.016)
    assert result.hits[0].reranked is True
    # Batch size 2 splits 3 candidates into [2, 1].
    assert [len(batch) for batch in model.batches] == [2, 1]


def test_reranker_tie_breaks_deterministically_by_chunk_id() -> None:
    model = _FakeModel({"a": 0.8, "b": 0.8})
    reranker = BGEReranker(device="cpu", model_factory=lambda **_: model)

    result = reranker.rerank(
        "query",
        [_fused("chk_z", "ev_1", "a", 0.5), _fused("chk_a", "ev_2", "b", 0.5)],
    )

    assert [h.chunk_id for h in result.hits] == ["chk_a", "chk_z"]


def test_reranker_disabled_or_small_corpus_skips_loading() -> None:
    called = False

    def _boom(**_):
        nonlocal called
        called = True
        raise AssertionError("model should not be loaded")

    disabled = BGEReranker(device="cpu", enabled=False, model_factory=_boom)
    small = BGEReranker(device="cpu", min_candidates_to_rerank=3, model_factory=_boom)
    cands = [_fused("chk_1", "ev_1", "first", 0.9), _fused("chk_2", "ev_2", "second", 0.4)]

    r1 = disabled.rerank("q", cands, top_k=1)
    r2 = small.rerank("q", cands)

    assert called is False
    assert r1.applied is False and [h.chunk_id for h in r1.hits] == ["chk_1"]
    assert r1.hits[0].reranked is False and r1.hits[0].rerank_score is None
    assert r2.applied is False and [h.chunk_id for h in r2.hits] == ["chk_1", "chk_2"]


def test_noop_reranker_preserves_order() -> None:
    noop = NoOpReranker()
    cands = [_fused("chk_1", "ev_1", "a", 0.9), _fused("chk_2", "ev_2", "b", 0.4)]

    result = noop.rerank("q", cands, top_k=1)

    assert result.applied is False
    assert result.latency_ms >= 0.0
    assert [h.chunk_id for h in result.hits] == ["chk_1"]


@pytest.mark.parametrize(
    "bad_scores",
    [
        [0.5],  # wrong count
        [0.5, float("nan")],
        [0.5, float("inf")],
        [0.5, True],
        [0.5, "0.9"],
    ],
)
def test_reranker_rejects_malformed_scores(bad_scores: list) -> None:
    class _BadModel:
        def compute_score(self, pairs, max_length=512):
            return bad_scores

    reranker = BGEReranker(device="cpu", model_factory=lambda **_: _BadModel())
    cands = [_fused("chk_1", "ev_1", "a", 0.9), _fused("chk_2", "ev_2", "b", 0.4)]

    with pytest.raises(RerankBackendError):
        reranker.rerank("q", cands)


def test_reranker_rejects_fp16_on_cpu_and_blank_query() -> None:
    with pytest.raises(RerankConfigurationError):
        BGEReranker(device="cpu", use_fp16=True)

    reranker = BGEReranker(device="cpu", model_factory=lambda **_: _FakeModel({}))
    with pytest.raises(RerankConfigurationError):
        reranker.rerank("   ", [])


def test_reranker_unload_and_context_manager() -> None:
    with BGEReranker(device="cpu", model_factory=lambda **_: _FakeModel({"a": 1.0, "b": 0.2})) as r:
        assert r.is_loaded is False
        r.rerank("q", [_fused("chk_1", "ev_1", "a", 0.5), _fused("chk_2", "ev_2", "b", 0.4)])
        assert r.is_loaded is True
    assert r.is_loaded is False


def test_missing_flagembedding_raises_actionable_error(monkeypatch) -> None:
    real_import = builtins.__import__

    def _missing(name, *args, **kwargs):
        if name == "FlagEmbedding":
            raise ImportError("no module named FlagEmbedding")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _missing)
    reranker = BGEReranker(device="cpu")
    with pytest.raises(RerankBackendUnavailableError, match="embeddings"):
        reranker.rerank("q", [_fused("chk_1", "ev_1", "a", 0.5), _fused("chk_2", "ev_2", "b", 0.4)])
