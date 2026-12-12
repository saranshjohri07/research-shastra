from types import SimpleNamespace

import pytest
from fastapi import FastAPI

import backend.app.main as main_module
import backend.app.checkpointer as checkpointer_module
from backend.app.retrieval.retriever import RetrievedEvidence
from backend.app.schemas.research import CitationResponse, EvidenceResponse


def test_build_checkpointer_pool_configuration(monkeypatch):
    created = {}

    class FakePool:
        def __init__(self, **kwargs):
            created.update(kwargs)

    class FakeSaver:
        def __init__(self, conn, serde):
            created["conn"] = conn
            created["serde"] = serde
            created["setup_called"] = False

        def setup(self):
            created["setup_called"] = True

    monkeypatch.setattr(checkpointer_module, "ConnectionPool", FakePool)
    monkeypatch.setattr(checkpointer_module, "PostgresSaver", FakeSaver)

    resources = checkpointer_module.build_checkpointer(
        "postgresql://user:pass@localhost:5432/db"
    )

    assert created["conninfo"] == "postgresql://user:pass@localhost:5432/db"
    assert created["min_size"] == 1
    assert created["max_size"] == 5
    assert created["open"] is True
    assert created["kwargs"]["autocommit"] is True
    assert "row_factory" in created["kwargs"]
    assert created["setup_called"] is True
    assert isinstance(created["serde"], checkpointer_module.JsonPlusSerializer)
    assert isinstance(resources.saver, FakeSaver)


def test_close_checkpointer_closes_pool():
    closed = {"value": False}

    class FakePool:
        def close(self):
            closed["value"] = True

    resources = SimpleNamespace(pool=FakePool(), saver=object())
    checkpointer_module.close_checkpointer(resources)
    assert closed["value"] is True


def test_saver_construction_failure_closes_pool(monkeypatch):
    closed = {"value": False}

    class FakePool:
        def __init__(self, **kwargs):
            pass

        def close(self):
            closed["value"] = True

    class FailingSaver:
        def __init__(self, conn, serde):
            raise RuntimeError("saver construction failed")

    monkeypatch.setattr(checkpointer_module, "ConnectionPool", FakePool)
    monkeypatch.setattr(checkpointer_module, "PostgresSaver", FailingSaver)

    with pytest.raises(RuntimeError, match="saver construction failed"):
        checkpointer_module.build_checkpointer(
            "******localhost:5432/db"
        )

    assert closed["value"] is True


def test_saver_setup_failure_closes_pool(monkeypatch):
    closed = {"value": False}

    class FakePool:
        def __init__(self, **kwargs):
            pass

        def close(self):
            closed["value"] = True

    class FailingSetupSaver:
        def __init__(self, conn, serde):
            pass

        def setup(self):
            raise RuntimeError("saver setup failed")

    monkeypatch.setattr(checkpointer_module, "ConnectionPool", FakePool)
    monkeypatch.setattr(checkpointer_module, "PostgresSaver", FailingSetupSaver)

    with pytest.raises(RuntimeError, match="saver setup failed"):
        checkpointer_module.build_checkpointer(
            "******localhost:5432/db"
        )

    assert closed["value"] is True


def test_lifespan_initializes_and_closes(monkeypatch):
    app = FastAPI()
    lifecycle = {"started": False, "recovered": False, "closed": False}

    class SettingsMock:
        database_url = "postgresql+psycopg://user:pass@localhost:5432/db"

        @property
        def normalized_database_url(self):
            return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)

    monkeypatch.setattr(main_module, "get_settings", lambda: SettingsMock())
    monkeypatch.setattr(
        main_module,
        "build_checkpointer",
        lambda url: lifecycle.update(started=True) or SimpleNamespace(saver=object(), pool=object()),
    )
    monkeypatch.setattr(
        main_module,
        "close_checkpointer",
        lambda resources: lifecycle.update(closed=True),
    )
    monkeypatch.setattr(
        main_module,
        "recover_pending_research_runs",
        lambda saver: lifecycle.update(recovered=True),
    )

    import asyncio

    async def run():
        async with main_module.lifespan(app):
            assert lifecycle["started"] is True
            assert lifecycle["recovered"] is True
            assert app.state.checkpointer_resources is not None

    asyncio.run(run())

    assert lifecycle["closed"] is True


def test_lifespan_startup_failure_propagates(monkeypatch):
    app = FastAPI()

    class SettingsMock:
        database_url = "postgresql://user:pass@localhost:5432/db"

        @property
        def normalized_database_url(self):
            return self.database_url

    monkeypatch.setattr(main_module, "get_settings", lambda: SettingsMock())
    monkeypatch.setattr(
        main_module,
        "build_checkpointer",
        lambda url: (_ for _ in ()).throw(RuntimeError("checkpointer setup failed")),
    )

    import asyncio

    async def run():
        async with main_module.lifespan(app):
            pass

    with pytest.raises(RuntimeError, match="checkpointer setup failed"):
        asyncio.run(run())


def test_health_endpoint_compatibility():
    from fastapi.testclient import TestClient

    with TestClient(main_module.app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_serializer_roundtrip_retrieved_evidence():
    """Verify RetrievedEvidence dataclass serializes and deserializes correctly."""
    serializer = checkpointer_module.build_checkpoint_serializer()

    evidence = RetrievedEvidence(
        evidence_id="E1",
        chunk_id="chunk-1",
        paper_id="paper-1",
        text="Supporting passage.",
        chunk_index=0,
        page_start=1,
        page_end=1,
        section="Methods",
        title="Paper",
        filename="paper.pdf",
        similarity=0.99,
    )

    serialized = serializer.dumps_typed(evidence)
    deserialized = serializer.loads_typed(serialized)

    assert isinstance(deserialized, RetrievedEvidence)
    assert deserialized.evidence_id == "E1"
    assert deserialized.chunk_id == "chunk-1"
    assert deserialized.paper_id == "paper-1"
    assert deserialized.text == "Supporting passage."
    assert deserialized.chunk_index == 0
    assert deserialized.page_start == 1
    assert deserialized.page_end == 1
    assert deserialized.section == "Methods"
    assert deserialized.title == "Paper"
    assert deserialized.filename == "paper.pdf"
    assert deserialized.similarity == 0.99


def test_serializer_roundtrip_citation_response():
    """Verify CitationResponse Pydantic model serializes and deserializes correctly."""
    serializer = checkpointer_module.build_checkpoint_serializer()

    citation = CitationResponse(
        evidence_id="E1",
        chunk_id="chunk-1",
        paper_id="paper-1",
        title="Paper",
        filename="paper.pdf",
        page_start=1,
        page_end=1,
        section="Methods",
    )

    serialized = serializer.dumps_typed(citation)
    deserialized = serializer.loads_typed(serialized)

    assert isinstance(deserialized, CitationResponse)
    assert deserialized.evidence_id == "E1"
    assert deserialized.chunk_id == "chunk-1"
    assert deserialized.paper_id == "paper-1"
    assert deserialized.title == "Paper"
    assert deserialized.filename == "paper.pdf"
    assert deserialized.page_start == 1
    assert deserialized.page_end == 1
    assert deserialized.section == "Methods"


def test_serializer_roundtrip_evidence_response():
    """Verify EvidenceResponse Pydantic model serializes and deserializes correctly."""
    serializer = checkpointer_module.build_checkpoint_serializer()

    evidence_resp = EvidenceResponse(
        evidence_id="E1",
        chunk_id="chunk-1",
        paper_id="paper-1",
        chunk_index=0,
        page_start=1,
        page_end=1,
        section="Methods",
        title="Paper",
        filename="paper.pdf",
        similarity=0.99,
        text="Supporting passage.",
    )

    serialized = serializer.dumps_typed(evidence_resp)
    deserialized = serializer.loads_typed(serialized)

    assert isinstance(deserialized, EvidenceResponse)
    assert deserialized.evidence_id == "E1"
    assert deserialized.chunk_id == "chunk-1"
    assert deserialized.paper_id == "paper-1"
    assert deserialized.chunk_index == 0
    assert deserialized.page_start == 1
    assert deserialized.page_end == 1
    assert deserialized.section == "Methods"
    assert deserialized.title == "Paper"
    assert deserialized.filename == "paper.pdf"
    assert deserialized.similarity == 0.99
    assert deserialized.text == "Supporting passage."


def test_serializer_allowed_modules_configuration():
    """Verify the serializer is configured with all required model types."""
    serializer = checkpointer_module.build_checkpoint_serializer()

    # Verify all required types can be serialized/deserialized without "Blocked deserialization" errors
    # This implicitly tests that they are in the allowed modules
    from backend.app.retrieval.retriever import RetrievedEvidence
    from backend.app.schemas.research import CitationResponse, EvidenceResponse

    # Test all three types can be serialized and deserialized correctly
    retrieved_evidence = RetrievedEvidence(
        evidence_id="E1", chunk_id="chunk-1", paper_id="paper-1",
        text="Test", chunk_index=0, page_start=1, page_end=1,
        section="Methods", title="Paper", filename="paper.pdf", similarity=0.99
    )
    citation = CitationResponse(
        evidence_id="E1", chunk_id="chunk-1", paper_id="paper-1",
        title="Paper", filename="paper.pdf", page_start=1, page_end=1, section="Methods"
    )
    evidence_resp = EvidenceResponse(
        evidence_id="E1", chunk_id="chunk-1", paper_id="paper-1",
        chunk_index=0, page_start=1, page_end=1, section="Methods",
        title="Paper", filename="paper.pdf", similarity=0.99, text="Test"
    )

    for obj in [retrieved_evidence, citation, evidence_resp]:
        serialized = serializer.dumps_typed(obj)
        deserialized = serializer.loads_typed(serialized)
        assert type(deserialized) is type(obj), f"Expected {type(obj)}, got {type(deserialized)}"
