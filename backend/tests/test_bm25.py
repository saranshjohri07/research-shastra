from uuid import UUID

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.db.base import Base
from backend.app.db.models import Chunk, Paper
from backend.app.retrieval.bm25 import bm25_search


P, OTHER = (str(UUID(int=i)) for i in (1, 2))


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for pid in (P, OTHER):
            session.add(Paper(id=pid, title="Title", filename="p.pdf",
                              file_path="p.pdf", page_count=3))
        for i, text in enumerate(["alpha beta", "alpha alpha", "alpha beta",
                                  "secret", "secret", "secret"]):
            session.add(Chunk(
                id=str(UUID(int=10+i)), paper_id=OTHER if i == 3 else P,
                chunk_index=6-i, text=text, section="Intro", page_start=1, page_end=2,
                vector_status={4: "stale", 5: "pending"}.get(i, "indexed"),
            ))
        session.commit()
        yield session


def test_ranking_and_provenance(db):
    first, second = bm25_search(db, P, "ALPHA!", 2)
    assert first.similarity > second.similarity > 0
    assert (first.evidence_id, first.chunk_id, first.paper_id, first.text) == (
        "E1", str(UUID(int=11)), P, "alpha alpha"
    )
    assert (first.page_start, first.page_end, first.section, first.title,
            first.filename) == (1, 2, "Intro", "Title", "p.pdf")


def test_isolation_and_index_status(db):
    assert bm25_search(db, P, "secret") == []
    assert bm25_search(db, OTHER, "secret")[0].paper_id == OTHER


def test_ties_are_stable(db):
    hits = bm25_search(db, P, "beta")
    assert [hit.chunk_index for hit in hits] == [4, 6]
    assert hits == bm25_search(db, P, "beta")


@pytest.mark.parametrize("query,k", [("", 5), ("...", 5), ("absent", 5), ("alpha", 0)])
def test_empty(db, query, k):
    assert bm25_search(db, P, query, k) == []
    assert bm25_search(db, str(UUID(int=999)), "alpha") == []
