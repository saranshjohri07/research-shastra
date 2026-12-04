from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.db.base import Base
from backend.app.db.models import Chunk, IndexingRun, Paper
from backend.app.db.session import get_db
from backend.app.ingestion.document import DocumentPage, ExtractedDocument
from backend.app.routers.papers import router
from backend.app.services import indexing_service, paper_storage


def test_upload_endpoint_processes_and_indexes_extracted_document(
    tmp_path,
    monkeypatch,
):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    upload_root = tmp_path / "uploads"
    storage_settings = SimpleNamespace(upload_dir=str(upload_root))
    monkeypatch.setattr(paper_storage, "settings", storage_settings)
    monkeypatch.setattr(paper_storage, "get_settings", lambda: storage_settings)
    monkeypatch.setattr(
        "backend.app.routers.papers.extract_pdf",
        lambda path: ExtractedDocument(
            filename=path.name,
            pages=[
                DocumentPage(
                    page_number=1,
                    text="ABSTRACT\nUpload integration evidence.",
                )
            ],
        ),
    )
    monkeypatch.setattr(
        indexing_service,
        "embed_texts",
        lambda texts: [[1.0, 0.0] for _ in texts],
    )
    vector_store = {}
    monkeypatch.setattr(
        indexing_service,
        "replace_paper_vectors",
        lambda paper, chunks, embeddings: vector_store.update(
            (chunk.id, chunk.text) for chunk in chunks
        ),
    )

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        response = client.post(
            "/papers/upload",
            files={"file": ("sample.pdf", b"%PDF-1.4 fixture", "application/pdf")},
        )
    assert response.status_code == 200, response.text
    payload = response.json()
    paper = db.get(Paper, payload["id"])
    chunks = db.scalars(
        select(Chunk).where(Chunk.paper_id == payload["id"])
    ).all()
    indexing_run = db.scalar(
        select(IndexingRun).where(IndexingRun.paper_id == payload["id"])
    )
    assert paper.index_status == "indexed"
    assert payload["indexing_status"] == "complete"
    assert payload["chunk_count"] == 1
    assert len(chunks) == 1
    assert chunks[0].vector_id == chunks[0].id
    assert chunks[0].id in vector_store
    assert indexing_run.status == "completed"
    assert paper_storage.resolve_stored_pdf(paper).is_relative_to(upload_root.resolve())
    db.close()
    engine.dispose()
