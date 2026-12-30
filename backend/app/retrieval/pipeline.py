"""Configurable single-paper retrieval for callers that opt in explicitly."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from .bm25 import bm25_search
from .hybrid import HybridEvidence, hybrid_search
from .query_rewriting import PaperContext, QueryPlan, Turn, rewrite_query
from .reranker import RerankedEvidence, rerank
from .retriever import RetrievedEvidence, retrieve_evidence


@dataclass(frozen=True)
class RetrievalConfig:
    method: Literal["dense", "bm25", "hybrid"] = "dense"
    rewrite: bool = False
    cross_encoder: bool = False
    candidate_depth: int | None = None
    top_k: int = 5
    rrf_k: int = 60
    batch_size: int = 8

    def __post_init__(self):
        if self.method not in ("dense", "bm25", "hybrid"):
            raise ValueError("Unknown retrieval method")
        if self.top_k < 1 or self.depth < self.top_k:
            raise ValueError("Candidate depth must cover a positive top_k")
        if self.rrf_k < 0 or self.batch_size < 1:
            raise ValueError("Invalid RRF constant or batch size")

    @property
    def depth(self) -> int:
        if self.candidate_depth is not None:
            return self.candidate_depth
        if self.cross_encoder:
            return max(20, self.top_k)
        return max(10, self.top_k) if self.method == "hybrid" else self.top_k


@dataclass(frozen=True)
class RetrievalResult:
    plan: QueryPlan
    config: RetrievalConfig
    hits: tuple[RetrievedEvidence | HybridEvidence | RerankedEvidence, ...]
    candidate_count: int

    @property
    def score_type(self) -> str:
        if self.config.cross_encoder:
            return "logit"
        return {"dense": "cosine", "bm25": "bm25", "hybrid": "rrf"}[self.config.method]


def retrieve(
    db: Session, paper: PaperContext, question: str, *,
    config: RetrievalConfig = RetrievalConfig(), history: Sequence[Turn] = (),
) -> RetrievalResult:
    """Search one selected paper once. The original dense API remains unchanged."""
    pid = paper.paper_id
    if not pid or not question.strip():
        raise ValueError("Select a paper and supply a question")
    plan = (rewrite_query(question, [paper], history) if config.rewrite else
            QueryPlan(question, question, (pid,), "disabled"))
    query = plan.retrieval_query
    if query is None:
        return RetrievalResult(plan, config, (), 0)
    depth = config.depth
    if config.method == "hybrid":
        pool = hybrid_search(db, pid, query, top_k=depth, candidate_depth=depth, k=config.rrf_k)
    elif config.method == "bm25":
        pool = bm25_search(db, pid, query, top_k=depth)
    else:
        pool = retrieve_evidence(db, pid, query, top_k=depth)
    if any(hit.paper_id != pid for hit in pool):
        raise ValueError("Retriever returned evidence outside the selected paper")
    if config.cross_encoder:
        hits = rerank(pid, query, pool, candidate_depth=depth, top_k=config.top_k,
                      batch_size=config.batch_size)
    else:
        hits = pool[:config.top_k]
    return RetrievalResult(plan, config, tuple(hits), len(pool))
