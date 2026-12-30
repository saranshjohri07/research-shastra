"""Optional local reranking of dense or fused evidence, independent of cosine gates."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite

from sqlalchemy.orm import Session

from .hybrid import HybridEvidence, hybrid_search
from .retriever import RetrievedEvidence, retrieve_evidence

MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
Candidate = RetrievedEvidence | HybridEvidence


class RerankingError(RuntimeError):
    """Model initialization, inference or score validation failed."""


@dataclass(frozen=True)
class RerankedEvidence:
    evidence_id: str
    original_rank: int
    reranked_rank: int
    reranker_score: float
    source: Candidate  # Original citation, metadata and all upstream scores.


@lru_cache(maxsize=1)
def _load_model():
    from sentence_transformers import CrossEncoder
    from torch.nn import Identity

    return CrossEncoder(MODEL, revision=REVISION, device="cpu", activation_fn=Identity())


def rerank(
    paper_id: str, question: str, candidates: Sequence[Candidate], *,
    candidate_depth: int = 20, top_k: int = 5, batch_size: int = 8,
) -> list[RerankedEvidence]:
    """Rank distinct in-scope candidates by raw logit, breaking ties by input rank."""
    if not question.strip() or top_k <= 0 or candidate_depth <= 0:
        return []
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    unique = {}
    for rank, hit in enumerate(candidates, 1):
        if hit.paper_id == paper_id:
            unique.setdefault(hit.chunk_id, (rank, hit))
        if len(unique) == candidate_depth:
            break
    if not unique:
        return []
    pairs = [(question, hit.text) for _, hit in unique.values()]
    try:
        predictions = _load_model().predict(
            pairs, batch_size=batch_size, show_progress_bar=False
        )
        scores = [float(score) for score in predictions]
        if len(scores) != len(pairs) or not all(map(isfinite, scores)):
            raise ValueError("Expected one finite logit per passage")
    except Exception as exc:
        raise RerankingError(f"Cross-encoder failed for {len(pairs)} candidates") from exc

    ranked = sorted(zip(scores, unique.values()), key=lambda row: (-row[0], row[1][0]))
    return [
        RerankedEvidence(f"E{i}", rank, i, score, hit)
        for i, (score, (rank, hit)) in enumerate(ranked[:top_k], 1)
    ]


def reranked_search(
    db: Session, paper_id: str, question: str, top_k: int = 5, *,
    candidate_depth: int = 20, batch_size: int = 8, hybrid: bool = True,
    rrf_k: int = 60,
) -> list[RerankedEvidence]:
    if top_k <= 0 or candidate_depth <= 0 or not question.strip():
        return []
    if hybrid:
        candidates = hybrid_search(db, paper_id, question, top_k=candidate_depth,
                                   candidate_depth=candidate_depth, k=rrf_k)
    else:
        candidates = retrieve_evidence(db, paper_id, question, top_k=candidate_depth)
    return rerank(paper_id, question, candidates, candidate_depth=candidate_depth,
                  top_k=top_k, batch_size=batch_size)
