"""Opt-in reciprocal rank fusion. Dense retrieval remains the application default."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from .bm25 import bm25_search
from .retriever import RetrievedEvidence, retrieve_evidence


@dataclass(frozen=True)
class HybridEvidence:
    evidence_id: str
    chunk_id: str
    paper_id: str
    text: str
    chunk_index: int
    page_start: int | None
    page_end: int | None
    section: str | None
    title: str
    filename: str
    dense_rank: int | None
    bm25_rank: int | None
    dense_score: float | None
    bm25_score: float | None
    fused_score: float


def fuse_rrf(
    paper_id: str,
    dense: list[RetrievedEvidence],
    bm25: list[RetrievedEvidence],
    *,
    k: int = 60,
    top_k: int = 5,
) -> list[HybridEvidence]:
    """Use the first original one-based position per chunk in each list."""
    if k < 0:
        raise ValueError("RRF k must be non-negative")
    if top_k <= 0:
        return []

    def positions(hits):
        ranked = {}
        for rank, hit in enumerate(hits, 1):
            if hit.paper_id == paper_id:
                ranked.setdefault(hit.chunk_id, (rank, hit))
        return ranked

    semantic, lexical = positions(dense), positions(bm25)
    candidates = []
    for cid in semantic.keys() | lexical.keys():
        dr, d = semantic.get(cid, (None, None))
        br, b = lexical.get(cid, (None, None))
        source = d or b
        score = sum(1 / (k + rank) for rank in (dr, br) if rank is not None)
        candidates.append((score, source, dr, br, d, b))

    candidates.sort(key=lambda row: (-row[0], row[1].chunk_index, row[1].chunk_id))
    return [
        HybridEvidence(
            evidence_id=f"E{rank}", chunk_id=hit.chunk_id, paper_id=hit.paper_id,
            text=hit.text, chunk_index=hit.chunk_index, page_start=hit.page_start,
            page_end=hit.page_end, section=hit.section, title=hit.title,
            filename=hit.filename, dense_rank=dr, bm25_rank=br,
            dense_score=d.similarity if d else None,
            bm25_score=b.similarity if b else None, fused_score=score,
        )
        for rank, (score, hit, dr, br, d, b) in enumerate(candidates[:top_k], 1)
    ]


def hybrid_search(
    db: Session, paper_id: str, question: str, top_k: int = 5, *,
    candidate_depth: int = 10, k: int = 60,
) -> list[HybridEvidence]:
    if top_k <= 0 or candidate_depth <= 0 or not question.strip():
        return []
    dense = retrieve_evidence(db, paper_id, question, top_k=candidate_depth)
    lexical = bm25_search(db, paper_id, question, top_k=candidate_depth)
    return fuse_rrf(paper_id, dense, lexical, k=k, top_k=top_k)
