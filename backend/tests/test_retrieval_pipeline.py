from dataclasses import replace
from unittest.mock import Mock

import pytest

from backend.app.retrieval import pipeline
from backend.app.retrieval.hybrid import fuse_rrf
from backend.app.retrieval.pipeline import RetrievalConfig, retrieve
from backend.app.retrieval.query_rewriting import PaperContext, Turn
from backend.app.retrieval.reranker import RerankedEvidence
from backend.app.retrieval.retriever import RetrievedEvidence
from evaluation.scripts.evaluate_retrieval import RetrievalEvaluator
from evaluation.scripts.select_retrieval import prefer_sections, score, section_leads

PAPER = PaperContext("p", "Study")
HIT = RetrievedEvidence("E1", "id", "p", "text", 1, 2, 3, "Results", "Study", "p.pdf", 0.8)


def test_dense_contract_and_no_hidden_rewrite(monkeypatch):
    dense = Mock(return_value=[HIT])
    monkeypatch.setattr(pipeline, "retrieve_evidence", dense)
    result = retrieve(None, PAPER, "Explain that further.")
    dense.assert_called_once_with(None, "p", "Explain that further.", top_k=5)
    assert result.hits == (HIT,)
    assert result.score_type == "cosine"
    assert result.plan.original == result.plan.retrieval_query
    assert result.candidate_count == 1


def test_bm25_score_and_cutoff(monkeypatch):
    lexical = Mock(return_value=[HIT, replace(HIT, chunk_id="id2")])
    monkeypatch.setattr(pipeline, "bm25_search", lexical)
    result = retrieve(None, PAPER, "text", config=RetrievalConfig(
        method="bm25", candidate_depth=30, top_k=1))
    lexical.assert_called_once_with(None, "p", "text", top_k=30)
    assert result.candidate_count == 2 and result.hits == (HIT,)
    assert result.score_type == "bm25"


def test_hybrid_rewritten_once_and_provenance(monkeypatch):
    lexical = replace(HIT, similarity=9)
    pool = fuse_rrf("p", [HIT], [lexical])
    hybrid = Mock(return_value=pool)
    rerank = Mock(return_value=[RerankedEvidence("E1", 1, 1, -3, pool[0])])
    rewrite = Mock(wraps=pipeline.rewrite_query)
    monkeypatch.setattr(pipeline, "rewrite_query", rewrite)
    monkeypatch.setattr(pipeline, "hybrid_search", hybrid)
    monkeypatch.setattr(pipeline, "rerank", rerank)
    result = retrieve(None, PAPER, "Explain that further.",
                      history=[Turn("user", "Describe sampling.", ("p",))],
                      config=RetrievalConfig("hybrid", rewrite=True, cross_encoder=True,
                                             candidate_depth=30, rrf_k=25, batch_size=4))
    rewrite.assert_called_once()
    query = result.plan.retrieval_query
    assert "sampling" in query and result.plan.original == "Explain that further."
    hybrid.assert_called_once_with(None, "p", query, top_k=30, candidate_depth=30, k=25)
    rerank.assert_called_once_with("p", query, pool, candidate_depth=30, top_k=5, batch_size=4)
    hit = result.hits[0]
    assert result.score_type == "logit" and hit.reranker_score == -3
    assert hit.source.dense_score == 0.8 and hit.source.bm25_score == 9
    assert hit.source.fused_score > 0
    assert (hit.source.chunk_id, hit.source.paper_id, hit.source.page_start,
            hit.source.page_end, hit.source.section) == ("id", "p", 2, 3, "Results")


def test_clarification_bypasses_retrieval_and_reranking(monkeypatch):
    blocked = Mock(side_effect=AssertionError("unnecessary search"))
    monkeypatch.setattr(pipeline, "hybrid_search", blocked)
    monkeypatch.setattr(pipeline, "rerank", blocked)
    result = retrieve(None, PAPER, "Explain that further.",
                      config=RetrievalConfig("hybrid", rewrite=True, cross_encoder=True))
    assert result.plan.clarification and result.plan.retrieval_query is None
    assert result.hits == () and result.candidate_count == 0
    blocked.assert_not_called()


def test_reject_out_of_scope_before_scoring(monkeypatch):
    monkeypatch.setattr(pipeline, "retrieve_evidence",
                        Mock(return_value=[replace(HIT, paper_id="other")]))
    with pytest.raises(ValueError, match="outside"):
        retrieve(None, PAPER, "query", config=RetrievalConfig(cross_encoder=True))


@pytest.mark.parametrize("args", [dict(method="unknown"), dict(top_k=0), dict(candidate_depth=4),
                                  dict(rrf_k=-1), dict(batch_size=0)])
def test_invalid_settings(args):
    with pytest.raises(ValueError):
        RetrievalConfig(**args)


def test_section_probe_uses_label_and_stable_fallback():
    hits = [dict(section=None), dict(section="1 I NTRODUCTION"), dict(section="ABSTRACT")]
    row = dict(plan=dict(original="Give me an overview"), retrieved_chunks=hits)
    assert prefer_sections(row)["retrieved_chunks"] == [hits[2], hits[1], hits[0]]
    assert row["retrieved_chunks"] == hits
    row["plan"]["original"] = "How many examples?"
    assert prefer_sections(row)["retrieved_chunks"] == hits


def test_section_leads_preserve_depth_and_unique_ids():
    inventory = [dict(chunk_id=str(i), section=label) for i, label in enumerate(
        ("Abstract", "Introduction", "Discussion", "Conclusion"))]
    row = dict(plan=dict(original="Summarize this study"),
               retrieved_chunks=[inventory[2], inventory[0], inventory[3]])
    assert section_leads(row, inventory)["retrieved_chunks"] == inventory[:3]
    assert section_leads(row, []) == row


def test_candidate_recall_is_separate_from_evidence_selection():
    class LocalMetrics(RetrievalEvaluator):
        def __init__(self):
            self.evidence_map = {"q": [{"matched_chunk_id": "12"}]}

    row = dict(question_id="q", retrieved_chunks=[dict(chunk_id=str(i)) for i in range(15)])
    result = score(LocalMetrics(), {"q": {"12"}}, [row])
    assert result["ranks"]["q"] == [13]
    m = result["metrics"]
    assert m["candidate_recall"] == 1
    assert m["recall_at_5"] == m["recall_at_10"] == m["mrr"] == m["ndcg_at_10"] == 0
    assert m["evidence_at_5"]["evidence_f1"] == 0
