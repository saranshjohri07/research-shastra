from dataclasses import replace
from inspect import signature
from unittest.mock import Mock

import pytest

from backend.app.retrieval import hybrid
from backend.app.retrieval.retriever import RetrievedEvidence, retrieve_evidence


def hit(cid, index=1, score=0.4):
    return RetrievedEvidence("E9", cid, "paper", "source " + cid, index,
                             2, 3, "Methods", "Title", "file.pdf", score)


def test_rrf_overlap_scores_and_provenance():
    a, b, c = hit("a"), hit("b"), hit("c")
    first, second, third = hybrid.fuse_rrf(
        "paper", [a, b], [replace(b, similarity=12.5), c]
    )
    assert first.fused_score == pytest.approx(1/62 + 1/61)
    assert (first.dense_rank, first.bm25_rank) == (2, 1)
    assert (first.dense_score, first.bm25_score) == (0.4, 12.5)
    assert (first.chunk_id, first.paper_id, first.text, first.chunk_index,
            first.page_start, first.page_end, first.section, first.title,
            first.filename) == ("b", "paper", "source b", 1, 2, 3,
                                "Methods", "Title", "file.pdf")
    assert second.bm25_rank is second.bm25_score is None
    assert third.dense_rank is third.dense_score is None
    assert [h.evidence_id for h in (first, second, third)] == ["E1", "E2", "E3"]
    assert not hasattr(first, "similarity")
    assert b.evidence_id == "E9"


def test_duplicates_and_foreign_candidates():
    a = hit("a")
    foreign = replace(a, paper_id="other")
    result = hybrid.fuse_rrf("paper", [a, a, foreign], [foreign, hit("b"), hit("b")], k=1)
    assert [h.chunk_id for h in result] == ["a", "b"]
    assert [h.fused_score for h in result] == [1/2, 1/3]
    assert hybrid.fuse_rrf("paper", [foreign], [foreign]) == []


@pytest.mark.parametrize("dense,bm25", [([], []), ([hit("x")], []), ([], [hit("x")])])
def test_empty_sources(dense, bm25):
    result = hybrid.fuse_rrf("paper", dense, bm25)
    assert len(result) == len(dense + bm25)
    if result:
        assert result[0].fused_score == pytest.approx(1/61)


@pytest.mark.parametrize("index,expected", [(0, "z"), (1, "a")])
def test_disjoint_tie_independent_of_source(index, expected):
    a, z = hit("a"), hit("z", index)
    for left, right in ((a, z), (z, a)):
        assert hybrid.fuse_rrf("paper", [left], [right], top_k=1)[0].chunk_id == expected


def test_candidate_depth_and_dense_compatibility(monkeypatch):
    assert signature(retrieve_evidence).parameters["top_k"].default == 5
    dense = Mock(return_value=[hit("a", score=-0.2), hit("b")])
    lexical = Mock(return_value=[hit("b")])
    monkeypatch.setattr(hybrid, "retrieve_evidence", dense)
    monkeypatch.setattr(hybrid, "bm25_search", lexical)
    result = hybrid.hybrid_search(None, "paper", "query", top_k=1, candidate_depth=7, k=2)
    for search in (dense, lexical):
        search.assert_called_once_with(None, "paper", "query", top_k=7)
    assert len(result) == 1
    assert result[0].fused_score == pytest.approx(1/4 + 1/3)
    assert hybrid.hybrid_search(None, "paper", " ") == []
    assert hybrid.hybrid_search(None, "paper", "query", candidate_depth=0) == []
    with pytest.raises(ValueError):
        hybrid.fuse_rrf("paper", [], [], k=-1)
