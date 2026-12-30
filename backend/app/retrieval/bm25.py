"""Independent lexical retrieval over the current indexed chunks of one paper."""

import math
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Chunk, Paper
from .retriever import RetrievedEvidence

K1 = 1.2
B = 0.75


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def bm25_search(
    db: Session, paper_id: str, question: str, top_k: int = 5
) -> list[RetrievedEvidence]:
    """Return positive matches. similarity holds raw BM25, never cosine confidence."""
    terms = sorted(set(_tokens(question)))
    if not terms or top_k <= 0:
        return []

    rows = db.execute(
        select(Chunk, Paper)
        .join(Paper, Paper.id == Chunk.paper_id)
        .where(Chunk.paper_id == paper_id, Chunk.vector_status == "indexed")
        .order_by(Chunk.chunk_index, Chunk.id)
    ).all()
    if not rows:
        return []

    counts = [Counter(_tokens(chunk.text)) for chunk, _ in rows]
    average = sum(doc.total() for doc in counts) / len(rows)
    if not average:
        return []

    # Smoothed inverse document frequency within this paper only.
    weights = {}
    for term in terms:
        df = sum(term in doc for doc in counts)
        weights[term] = math.log1p((len(rows) - df + 0.5) / (df + 0.5))

    matches = []
    for (chunk, paper), doc in zip(rows, counts):
        norm = K1 * (1 - B + B * doc.total() / average)
        score = sum(
            weight * (K1 + 1) * doc[t] / (doc[t] + norm)
            for t, weight in weights.items() if doc[t]
        )
        if score > 0:
            matches.append((score, chunk, paper))

    # Stable sort retains chunk index and ID order for equal scores.
    matches.sort(key=lambda match: match[0], reverse=True)
    return [
        RetrievedEvidence(
            evidence_id=f"E{rank}", chunk_id=chunk.id, paper_id=paper.id,
            text=chunk.text, chunk_index=chunk.chunk_index,
            page_start=chunk.page_start, page_end=chunk.page_end,
            section=chunk.section, title=paper.title, filename=paper.filename,
            similarity=score,
        )
        for rank, (score, chunk, paper) in enumerate(matches[:top_k], 1)
    ]
