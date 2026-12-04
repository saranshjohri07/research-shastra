from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.db.base import Base
from backend.app.db.models import Paper
from backend.app.db.session import get_db
from backend.app.routers.papers import router
from backend.app.services import paper_storage


def _client(tmp_path, monkeypatch, file_path):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine)
    paper_id = str(uuid4())
    db.add(
        Paper(
            id=paper_id,
            title="PDF test",
            filename="paper.pdf",
            file_path=str(file_path),
            page_count=1,
        )
    )
    db.commit()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app), db, engine, paper_id


def test_paper_pdf_is_served_inline_within_storage_root(tmp_path, monkeypatch):
    root = tmp_path / "uploads"
    root.mkdir()
    pdf = root / "stored.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(
        paper_storage,
        "get_settings",
        lambda: SimpleNamespace(upload_dir=str(root)),
    )
    client, db, engine, paper_id = _client(tmp_path, monkeypatch, pdf)
    response = client.get(f"/papers/{paper_id}/pdf")
    assert response.status_code == 200
    assert response.content == b"%PDF-1.4 test"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline;")
    db.close()
    engine.dispose()


def test_paper_pdf_rejects_missing_and_outside_files(tmp_path, monkeypatch):
    root = tmp_path / "uploads"
    root.mkdir()
    monkeypatch.setattr(
        paper_storage,
        "get_settings",
        lambda: SimpleNamespace(upload_dir=str(root)),
    )
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"%PDF-1.4 private")
    client, db, engine, paper_id = _client(tmp_path, monkeypatch, outside)
    assert client.get(f"/papers/{paper_id}/pdf").status_code == 500
    assert client.get(f"/papers/{uuid4()}/pdf").status_code == 404
    db.close()
    engine.dispose()

    client, db, engine, paper_id = _client(tmp_path, monkeypatch, root / "missing.pdf")
    assert client.get(f"/papers/{paper_id}/pdf").status_code == 404
    db.close()
    engine.dispose()
