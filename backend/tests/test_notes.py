from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.db.base import Base
from backend.app.db.models import Chunk, Conversation, ConversationPaper, Paper, ResearchRun, ResearchRunPaper
from backend.app.db.session import get_db
from backend.app.routers.notes import router


@pytest.fixture
def client_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        paper_id = str(uuid4())
        other_paper_id = str(uuid4())
        conversation_id = str(uuid4())
        run_id = str(uuid4())
        chunk_id = str(uuid4())
        db.add_all(
            [
                Paper(id=paper_id, title="Paper", filename="paper.pdf", file_path="paper.pdf", page_count=1),
                Paper(id=other_paper_id, title="Other", filename="other.pdf", file_path="other.pdf", page_count=1),
            ]
        )
        db.flush()
        db.add(Conversation(id=conversation_id, paper_id=paper_id, title="Conversation"))
        db.add(
            ResearchRun(
                id=run_id,
                question="Question",
                status="completed",
                thread_id=run_id,
                conversation_id=conversation_id,
            )
        )
        db.flush()
        db.add(ConversationPaper(conversation_id=conversation_id, paper_id=paper_id, position=0))
        db.add(ResearchRunPaper(research_run_id=run_id, paper_id=paper_id, position=0))
        db.add(
            Chunk(
                id=chunk_id,
                paper_id=paper_id,
                chunk_index=0,
                text="Source",
                vector_status="indexed",
            )
        )
        db.commit()
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_db] = lambda: db
        yield TestClient(app), paper_id, other_paper_id, conversation_id, run_id, chunk_id
    engine.dispose()


def test_note_crud_and_consistent_references(client_db):
    client, paper_id, _, conversation_id, run_id, chunk_id = client_db
    created = client.post(
        "/notes",
        json={
            "content": "Review this source",
            "paper_id": paper_id,
            "chunk_id": chunk_id,
            "conversation_id": conversation_id,
            "research_run_id": run_id,
        },
    )
    assert created.status_code == 201
    note_id = created.json()["id"]
    assert created.json()["chunk_id"] == chunk_id
    assert client.get(f"/notes?paper_id={paper_id}").json()[0]["id"] == note_id
    assert client.patch(f"/notes/{note_id}", json={"content": "Updated"}).json()["content"] == "Updated"
    assert client.get(f"/notes/{note_id}").json()["content"] == "Updated"
    assert client.delete(f"/notes/{note_id}").status_code == 204
    assert client.get(f"/notes/{note_id}").status_code == 404


def test_note_rejects_missing_or_cross_paper_chunk(client_db):
    client, paper_id, other_paper_id, _, run_id, chunk_id = client_db
    missing = client.post("/notes", json={"content": "bad", "paper_id": paper_id, "chunk_id": str(uuid4())})
    assert missing.status_code == 404
    mismatched = client.post(
        "/notes",
        json={"content": "bad", "paper_id": other_paper_id, "chunk_id": chunk_id},
    )
    assert mismatched.status_code == 422
    mismatched_run = client.post(
        "/notes",
        json={
            "content": "bad",
            "paper_id": other_paper_id,
            "research_run_id": run_id,
        },
    )
    assert mismatched_run.status_code == 422
