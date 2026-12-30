from unittest.mock import Mock

import pytest

from backend.app.retrieval import reranker as ce
from backend.app.retrieval.hybrid import fuse_rrf
from backend.app.retrieval.retriever import RetrievedEvidence


def hit(cid, pid="p"):
    return RetrievedEvidence("E" + cid, cid, pid, "text " + cid, int(cid),
                             2, 4, "Results", "Title", "paper.pdf", 0.3)


@pytest.fixture
def model(monkeypatch):
    fake = Mock()
    monkeypatch.setattr(ce, "_load_model", lambda: fake)
    return fake


def test_batched_order_scope_and_preservation(model):
    original = [hit("1"), hit("2", "other"), hit("1"), hit("3"), hit("4")]
    model.predict.return_value = [-4, -2]
    hits = ce.rerank("p", "query", original, candidate_depth=2, batch_size=1)
    model.predict.assert_called_once_with(
        [("query", "text 1"), ("query", "text 3")], batch_size=1, show_progress_bar=False
    )
    assert [h.original_rank for h in hits] == [4, 1]
    assert [h.reranked_rank for h in hits] == [1, 2]
    assert hits[0].source is original[3]
    assert hits[0].evidence_id == "E1" and hits[0].source.evidence_id == "E3"
    assert hits[0].reranker_score == -2 and hits[0].source.similarity == 0.3
    assert not hasattr(hits[0], "similarity")


def test_hybrid_provenance_and_ties(model):
    fused = fuse_rrf("p", [hit("1"), hit("2")], [hit("2")])
    model.predict.return_value = [1, 1]
    result = ce.rerank("p", "query", fused, top_k=1)
    assert len(result) == 1
    source = result[0].source
    assert source is fused[0]
    assert (source.chunk_id, source.paper_id, source.text, source.title,
            source.filename, source.section, source.page_start, source.page_end) == (
        "2", "p", "text 2", "Title", "paper.pdf", "Results", 2, 4
    )
    assert (source.dense_rank, source.bm25_rank) == (2, 1)
    assert source.fused_score == pytest.approx(1/62 + 1/61)


def test_no_candidates(model):
    assert ce.rerank("p", "query", []) == []
    assert ce.rerank("p", "query", [hit("1", "other")]) == []
    assert ce.rerank("p", " ", [hit("1")]) == []
    assert ce.rerank("p", "query", [hit("1")], top_k=0) == []
    with pytest.raises(ValueError):
        ce.rerank("p", "query", [hit("1")], batch_size=0)
    model.predict.assert_not_called()


@pytest.mark.parametrize("scores", [[], [float("nan")], [float("inf")], [1, 2]])
def test_invalid_scores(model, scores):
    model.predict.return_value = scores
    with pytest.raises(ce.RerankingError):
        ce.rerank("p", "query", [hit("1")])


def test_failure_is_explicit(monkeypatch, model):
    model.predict.side_effect = RuntimeError("inference")
    with pytest.raises(ce.RerankingError) as err:
        ce.rerank("p", "query", [hit("1")])
    assert isinstance(err.value.__cause__, RuntimeError)
    monkeypatch.setattr(ce, "_load_model", Mock(side_effect=OSError("weights")))
    with pytest.raises(ce.RerankingError) as err:
        ce.rerank("p", "query", [hit("1")])
    assert isinstance(err.value.__cause__, OSError)


def test_opt_in_pipeline(monkeypatch, model):
    original = [hit(str(i)) for i in range(1, 9)]
    dense = Mock(return_value=original)
    hybrid = Mock(return_value=fuse_rrf("p", original, [], top_k=8))
    monkeypatch.setattr(ce, "retrieve_evidence", dense)
    monkeypatch.setattr(ce, "hybrid_search", hybrid)
    model.predict.return_value = list(range(8))
    assert len(ce.reranked_search(None, "p", "query")) == 5
    hybrid.assert_called_once_with(None, "p", "query", top_k=20, candidate_depth=20, k=60)
    assert len(ce.reranked_search(None, "p", "query", 3, hybrid=False, candidate_depth=8)) == 3
    dense.assert_called_once_with(None, "p", "query", top_k=8)


def test_binary_ndcg_cutoff_and_ideal():
    from math import log2
    from evaluation.scripts.analyze_reranking import ndcg

    assert ndcg([1, 2], 2, 5) == 1
    assert ndcg([6], 1, 5) == 0
    assert ndcg([2], 2, 10) == pytest.approx((1/log2(3))/(1+1/log2(3)))
