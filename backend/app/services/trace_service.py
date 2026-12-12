import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.models import ResearchRun, TraceEvent
from ..db.session import SessionLocal


TraceCallback = Callable[[dict[str, Any], str], None]


def _event_key(event: dict[str, Any]) -> str:
    canonical = json.dumps(event, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def persist_trace_events(
    research_run_id: str,
    events: list[dict[str, Any]],
    bind=None,
) -> list[dict[str, Any]]:
    if not events:
        return []
    if bind is None:
        return []

    for attempt in range(3):
        db = SessionLocal(bind=bind)
        try:
            with db.begin():
                run = db.get(ResearchRun, research_run_id)
                if run is None:
                    raise ValueError(f"Research run {research_run_id} was not found")
                existing_rows = db.scalars(
                    select(TraceEvent).where(
                        TraceEvent.research_run_id == research_run_id
                    )
                ).all()
                existing_keys = {
                    row.payload.get("_event_key")
                    for row in existing_rows
                    if isinstance(row.payload, dict)
                }
                sequence = db.scalar(
                    select(func.max(TraceEvent.sequence)).where(
                        TraceEvent.research_run_id == research_run_id
                    )
                )
                sequence = 0 if sequence is None else sequence
                inserted: list[dict[str, Any]] = []
                for event in events:
                    key = _event_key(event)
                    if key in existing_keys:
                        continue
                    sequence += 1
                    timestamp = event.get("timestamp")
                    created_at = (
                        datetime.fromisoformat(timestamp)
                        if isinstance(timestamp, str)
                        else None
                    )
                    payload = {
                        "thread_id": event["thread_id"],
                        "stage": event["stage"],
                        "status": event["status"],
                        "timestamp": timestamp,
                        "message": event["message"],
                        "metadata": event.get("metadata", {}),
                        "_event_key": key,
                    }
                    db.add(
                        TraceEvent(
                            research_run_id=research_run_id,
                            stage=event["stage"],
                            event_type=event.get("event_type", event["status"]),
                            thread_id=event["thread_id"],
                            sequence=sequence,
                            payload=payload,
                            created_at=created_at,
                        )
                    )
                    inserted.append({**event, "sequence": sequence})
                    existing_keys.add(key)
                return inserted
        except IntegrityError:
            if attempt == 2:
                raise
        finally:
            db.close()
    return []


def persist_graph_trace(
    research_run_id: str,
    events: list[dict[str, Any]],
    callback: TraceCallback | None = None,
    bind=None,
) -> None:
    inserted = persist_trace_events(research_run_id, events, bind=bind)
    if callback is not None:
        for event in inserted:
            callback(event, _sse_event_type(event))


def record_lifecycle_event(
    research_run_id: str,
    thread_id: str,
    event_type: str,
    message: str,
    *,
    status: str = "completed",
    metadata: dict[str, Any] | None = None,
    bind=None,
) -> dict[str, Any] | None:
    event = {
        "thread_id": thread_id,
        "stage": "run",
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": message,
        "metadata": metadata or {},
        "event_type": event_type,
    }
    inserted = persist_trace_events(research_run_id, [event], bind=bind)
    return inserted[0] if inserted else None


def list_trace_events(
    db: Session,
    research_run_id: str,
    after_sequence: int = 0,
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(TraceEvent)
        .where(
            TraceEvent.research_run_id == research_run_id,
            TraceEvent.sequence > after_sequence,
        )
        .order_by(TraceEvent.sequence)
    ).all()
    return [
        {
            "sequence": row.sequence,
            "thread_id": row.thread_id,
            "stage": row.stage,
            "status": row.payload.get("status", row.event_type),
            "timestamp": row.payload.get("timestamp"),
            "message": row.payload.get("message", ""),
            "metadata": row.payload.get("metadata", {}),
            "event_type": row.event_type,
        }
        for row in rows
    ]


def _sse_event_type(event: dict[str, Any]) -> str:
    if event.get("event_type") == "checkpoint_required":
        return "checkpoint_required"
    status = event["status"]
    if status == "started":
        return "agent_started"
    if status == "completed":
        return "agent_completed"
    if status == "failed":
        return "error"
    return "agent_update"


def iter_graph_execution(
    graph,
    graph_input,
    config,
    research_run_id: str,
    bind=None,
):
    seen: set[str] = set()
    if not hasattr(graph, "stream"):
        result = dict(graph.invoke(graph_input, config=config))
        events = result.get("trace", [])
        persist_graph_trace(research_run_id, events, bind=bind)
        yield "result", result
        return

    interrupt_values: list[Any] = []
    for update in graph.stream(graph_input, config=config, stream_mode="updates"):
        if not isinstance(update, dict):
            continue
        for node_update in update.values():
            if not isinstance(node_update, dict):
                continue
            for event in node_update.get("trace", []):
                key = _event_key(event)
                if key in seen:
                    continue
                seen.add(key)
                inserted = persist_trace_events(research_run_id, [event], bind=bind)
                if inserted:
                    yield _sse_event_type(event), inserted[0]
            pending = node_update.get("__interrupt__", [])
            if pending:
                interrupt_values.extend(pending)
                first_trace = node_update.get("trace", [])
                thread_id = first_trace[-1]["thread_id"] if first_trace else config["configurable"]["thread_id"]
                checkpoint_event = {
                    "thread_id": thread_id,
                    "stage": "human_checkpoint",
                    "status": "started",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "message": "Human review decision is required",
                    "metadata": {
                        "type": "human_review",
                        "interrupts": [
                            getattr(item, "value", item) for item in pending
                        ],
                    },
                    "event_type": "checkpoint_required",
                }
                inserted = persist_trace_events(
                    research_run_id, [checkpoint_event], bind=bind
                )
                if inserted:
                    yield "checkpoint_required", inserted[0]

    snapshot = graph.get_state(config)
    result = dict(snapshot.values)
    if interrupt_values or snapshot.interrupts:
        result["__interrupt__"] = interrupt_values or list(snapshot.interrupts)
    yield "result", result
