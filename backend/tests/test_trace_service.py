from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db.base import Base
from backend.app.db.models import ResearchRun, TraceEvent
from backend.app.services import trace_service


def test_trace_sequence_deduplicates_reconciliation_and_preserves_reexecution(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, class_=Session)
    monkeypatch.setattr(trace_service, "SessionLocal", factory)
    run_id = str(uuid4())
    with factory() as db:
        db.add(
            ResearchRun(
                id=run_id,
                question="Question",
                status="running",
                thread_id=run_id,
            )
        )
        db.commit()

    first = {
        "thread_id": run_id,
        "stage": "planner",
        "status": "started",
        "timestamp": "2026-11-25T00:00:00+00:00",
        "message": "Planning",
        "metadata": {},
    }
    replayed = trace_service.persist_trace_events(run_id, [first], bind=engine)
    duplicate = trace_service.persist_trace_events(run_id, [first], bind=engine)
    repeated_execution = {
        **first,
        "timestamp": "2026-11-25T00:01:00+00:00",
    }
    assert replayed[0]["sequence"] == 1
    assert duplicate == []
    assert trace_service.persist_trace_events(
        run_id, [repeated_execution], bind=engine
    )[0]["sequence"] == 2
    with factory() as db:
        events = trace_service.list_trace_events(db, run_id)
        rows = db.scalars(
            select(TraceEvent).where(TraceEvent.research_run_id == run_id)
        ).all()
    assert [event["sequence"] for event in events] == [1, 2]
    assert [event["timestamp"] for event in events] == [
        first["timestamp"],
        repeated_execution["timestamp"],
    ]
    assert len(rows) == 2
    engine.dispose()
