import json
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db.base import Base
from backend.app.db.models import Paper, ResearchRun
from backend.app.db.session import get_db
from backend.app.routers import research as research_router
from backend.app.services import trace_service


@pytest.fixture
def api(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'acceptance.sqlite'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, class_=Session)
    monkeypatch.setattr(trace_service, "SessionLocal", factory)
    paper_id = str(uuid4())
    with factory() as db:
        db.add(
            Paper(
                id=paper_id,
                title="Stream paper",
                filename="stream.pdf",
                file_path="stream.pdf",
                page_count=1,
            )
        )
        db.commit()
    app = FastAPI()
    app.state.checkpointer_resources = SimpleNamespace(saver=object())
    app.include_router(research_router.router)
    app.dependency_overrides[get_db] = lambda: factory()
    yield TestClient(app), factory, paper_id
    engine.dispose()


def _trace(stage, status, timestamp):
    return {
        "thread_id": "",
        "stage": stage,
        "status": status,
        "timestamp": timestamp,
        "message": f"{stage} {status}",
        "metadata": {},
    }


class FakeStreamingGraph:
    def __init__(self, state, interrupt=False):
        self.state = state
        self.interrupt = interrupt

    def stream(self, graph_input, config, stream_mode):
        assert stream_mode == "updates"
        thread_id = config["configurable"]["thread_id"]
        started = _trace("planner", "started", "2026-11-25T01:00:00+00:00")
        started["thread_id"] = thread_id
        completed = _trace("planner", "completed", "2026-11-25T01:00:01+00:00")
        completed["thread_id"] = thread_id
        yield {"planner": {"trace": [started, completed]}}
        if self.interrupt:
            yield {
                "human_checkpoint": {
                    "trace": [],
                    "__interrupt__": [
                        SimpleNamespace(
                            value={"type": "human_review", "question": "Review"}
                        )
                    ],
                }
            }

    def get_state(self, config):
        snapshot = SimpleNamespace(values=self.state, interrupts=[])
        if self.interrupt:
            snapshot.interrupts = [
                SimpleNamespace(value={"type": "human_review", "question": "Review"})
            ]
        return snapshot


@pytest.mark.parametrize(
    ("interrupt", "expected_events"),
    [
        (True, ["run_started", "agent_started", "agent_completed", "checkpoint_required"]),
        (False, ["run_started", "agent_started", "agent_completed", "run_completed"]),
    ],
)
def test_post_stream_persists_ordered_trace_and_run_history(
    api, monkeypatch, interrupt, expected_events
):
    client, factory, paper_id = api
    active_graph = {}

    def build_graph(db, checkpointer=None):
        return active_graph["graph"]

    monkeypatch.setattr(research_router, "build_research_graph", build_graph)
    original_stream = FakeStreamingGraph.stream

    def stream_with_real_thread(self, graph_input, config, stream_mode):
        self.state["thread_id"] = config["configurable"]["thread_id"]
        yield from original_stream(self, graph_input, config, stream_mode)

    monkeypatch.setattr(FakeStreamingGraph, "stream", stream_with_real_thread)
    question = "What is supported?"
    # The route creates the persisted run before opening the stream.
    # State is completed or paused depending on the fixture variant.
    graph_state = {
        "question": question,
        "thread_id": "",
        "paper_ids": [paper_id],
        "top_k": 5,
        "status": "running" if interrupt else "completed",
        "trace": [],
        "draft_answer": None if interrupt else "Answer [E1]",
        "answerable": not interrupt,
        "citations": [],
        "retrieved_chunks": [],
        "selected_evidence": [],
    }
    active_graph["graph"] = FakeStreamingGraph(graph_state, interrupt=interrupt)
    response = client.post(
        "/research/graph/query/stream",
        json={"paper_ids": [paper_id], "question": question},
    )
    assert response.status_code == 200
    received = [
        line.split(":", 1)[1].strip()
        for line in response.text.splitlines()
        if line.startswith("event:")
    ]
    assert received == expected_events
    run_id = json.loads(
        next(line[6:] for line in response.text.splitlines() if line.startswith("data:"))
    )["research_run_id"]

    newer_id = str(uuid4())
    with factory() as db:
        db.add(
            ResearchRun(
                id=newer_id,
                question="Newer history item",
                status="completed",
                thread_id=newer_id,
                created_at=datetime.now(timezone.utc) + timedelta(minutes=1),
            )
        )
        db.commit()
        run = db.get(research_router.ResearchRun, run_id)
        assert run.thread_id == run_id
        trace_response = client.get(f"/research/runs/{run_id}/trace")
        history_response = client.get("/research/runs")
    assert trace_response.status_code == 200
    persisted = trace_response.json()["events"]
    assert [event["sequence"] for event in persisted] == list(range(1, len(persisted) + 1))
    assert [event["stage"] for event in persisted[:2]] == ["run", "planner"]
    reconnect = client.get(
        f"/research/runs/{run_id}/trace?after_sequence=1"
    ).json()["events"]
    assert reconnect == persisted[1:]
    history = history_response.json()
    assert [item["research_run_id"] for item in history[:2]] == [newer_id, run_id]


def test_research_trace_and_run_history_return_404_for_unknown_run(api):
    client, _, _ = api
    missing_id = str(uuid4())
    assert client.get(f"/research/runs/{missing_id}/trace").status_code == 404
    assert client.get(f"/research/runs/{missing_id}").status_code == 404


def test_sse_disconnect_drains_execution_and_persists_result(api, monkeypatch):
    client, factory, paper_id = api
    active_graph = FakeStreamingGraph(
        {
            "question": "Disconnect",
            "thread_id": "",
            "paper_ids": [paper_id],
            "top_k": 5,
            "status": "completed",
            "trace": [],
            "draft_answer": "Recovered answer [E1]",
            "answerable": True,
            "citations": [],
            "retrieved_chunks": [],
            "selected_evidence": [],
        }
    )
    monkeypatch.setattr(
        research_router,
        "build_research_graph",
        lambda db, checkpointer=None: active_graph,
    )
    request = SimpleNamespace(app=client.app)
    with factory() as db:
        response = research_router.query_research_graph_stream(
            research_router.GraphResearchRequest(
                paper_ids=[paper_id],
                question="Disconnect",
            ),
            request,
            db,
        )

    async def disconnect_after_start():
        iterator = response.body_iterator
        first_event = await iterator.__anext__()
        await iterator.aclose()
        return first_event

    first_event = asyncio.run(disconnect_after_start())
    assert "run_started" in first_event
    with factory() as db:
        run = db.scalar(
            select(research_router.ResearchRun).where(
                research_router.ResearchRun.question == "Disconnect"
            )
        )
        assert run.status == "completed"
        assert run.answer == "Recovered answer [E1]"
        assert trace_service.list_trace_events(db, run.id)


def test_resume_sse_stream_persists_and_emits_graph_events(api, monkeypatch):
    client, factory, _ = api
    run_id = str(uuid4())
    thread_id = run_id
    with factory() as db:
        db.add(
            ResearchRun(
                id=run_id,
                question="Resume stream",
                status="running",
                thread_id=thread_id,
                top_k=5,
            )
        )
        db.commit()
    checkpoint_config = {
        "configurable": {
            "thread_id": thread_id,
            "checkpoint_ns": "review",
            "checkpoint_id": "review-checkpoint",
        }
    }

    class ResumableGraph:
        resumed = False

        def get_state(self, config):
            assert config["configurable"]["thread_id"] == thread_id
            if self.resumed:
                return SimpleNamespace(
                    values={
                        "question": "Resume stream",
                        "thread_id": thread_id,
                        "paper_ids": [],
                        "top_k": 5,
                        "status": "completed",
                        "user_decision": "continue",
                        "draft_answer": "Grounded [E1]",
                        "answerable": True,
                        "trace": [],
                    },
                    interrupts=[],
                    config=checkpoint_config,
                )
            return SimpleNamespace(
                values={"thread_id": thread_id},
                interrupts=[
                    SimpleNamespace(value={"type": "human_review"})
                ],
                config=checkpoint_config,
            )

        def stream(self, command, config, stream_mode):
            assert command.resume == {
                "decision": "approved",
                "feedback": "Reviewed",
            }
            self.resumed = True
            event = _trace(
                "human_checkpoint",
                "completed",
                "2026-11-25T02:00:00+00:00",
            )
            event["thread_id"] = thread_id
            yield {"human_checkpoint": {"trace": [event]}}
            reasoner_event = _trace(
                "reasoner",
                "completed",
                "2026-11-25T02:00:01+00:00",
            )
            reasoner_event["thread_id"] = thread_id
            yield {"reasoner": {"trace": [event, reasoner_event]}}

    graph = ResumableGraph()
    monkeypatch.setattr(
        research_router,
        "build_research_graph",
        lambda db, checkpointer=None: graph,
    )
    response = client.post(
        f"/research/runs/{run_id}/resume/stream",
        json={"decision": "approved", "feedback": "Reviewed"},
    )
    assert response.status_code == 200
    event_names = [
        line.split(":", 1)[1].strip()
        for line in response.text.splitlines()
        if line.startswith("event:")
    ]
    assert event_names == [
        "run_started",
        "agent_completed",
        "agent_completed",
        "run_completed",
    ]
    with factory() as db:
        run = db.get(ResearchRun, run_id)
        persisted_events = trace_service.list_trace_events(db, run_id)
    assert run.status == "completed"
    assert run.thread_id == thread_id
    assert [item["stage"] for item in persisted_events if item["stage"] != "run"] == [
        "human_checkpoint",
        "reasoner",
    ]
