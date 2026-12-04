from datetime import datetime, timezone
import json
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from fastapi.responses import StreamingResponse
import anyio
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command

from ..db.models import (
    HumanCheckpointDecision,
    Paper,
    ResearchRun,
    ResearchRunPaper,
)
from ..db.session import get_db
from ..db.session import SessionLocal
from ..schemas.research import (
    CitationResponse,
    EvidenceResponse,
    ResearchQueryRequest,
    ResearchQueryResponse,
)
from ..services.research_service import answer_research_query
from ..services.research_recovery import persist_graph_result
from ..services.trace_service import (
    iter_graph_execution,
    list_trace_events,
    record_lifecycle_event,
)
from ..agents.workflow import build_research_graph


router = APIRouter(prefix="/research", tags=["research"])


class ManagedStreamingResponse(StreamingResponse):
    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            close = getattr(self.body_iterator, "aclose", None)
            if close is not None:
                await close()





@router.post("/query", response_model=ResearchQueryResponse)
def query_research(
    request: ResearchQueryRequest,
    db: Session = Depends(get_db),
) -> ResearchQueryResponse:
    return answer_research_query(db, request)


class GraphResearchRequest(BaseModel):
    paper_ids: list[UUID] = Field(min_length=1)
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="before")
    @classmethod
    def reject_client_thread_id(cls, values: Any) -> Any:
        if isinstance(values, dict) and "thread_id" in values:
            raise ValueError("thread_id is assigned from the persisted research run")
        if isinstance(values, dict) and "user_decision" in values:
            raise ValueError("user_decision must be submitted through human review")
        return values


class GraphEvidenceResponse(EvidenceResponse):
    model_config = ConfigDict(from_attributes=True)


class GraphResearchResponse(BaseModel):
    research_run_id: str
    question: str
    thread_id: str
    paper_ids: list[str]
    top_k: int
    query_type: str | None = None
    sub_questions: list[str] = Field(default_factory=list)
    retrieval_plan: dict[str, Any] | None = None
    retrieved_chunks: list[GraphEvidenceResponse] = Field(default_factory=list)
    selected_evidence: list[GraphEvidenceResponse] = Field(default_factory=list)
    confidence: float | None = None
    user_decision: Literal["continue", "flag"] | None = None
    draft_answer: str | None = None
    answerable: bool | None = None
    abstention_reason: str | None = None
    citations: list[CitationResponse] = Field(default_factory=list)
    validation: dict[str, Any] | None = None
    trace: list[dict[str, Any]] = Field(default_factory=list)
    interrupts: list[dict[str, Any]] = Field(default_factory=list)
    status: Literal[
        "pending",
        "running",
        "completed",
        "abstained",
        "failed",
        "flagged",
        "awaiting_review",
    ]
    error: str | None = None


class ResumeResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    feedback: str | None = None


class ResearchRunSummary(BaseModel):
    research_run_id: str
    question: str
    status: str
    answer: str | None
    answerable: bool | None
    thread_id: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ResearchTraceResponse(BaseModel):
    research_run_id: str
    thread_id: str | None
    events: list[dict[str, Any]]


def _sse(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, default=str)}\n\n"


def _trace_bind(db: Session):
    return db.get_bind() if hasattr(db, "get_bind") else None


def _trace_sse_payload(
    research_run_id: str,
    sequence: int,
    event: dict[str, Any],
) -> dict[str, Any]:
    return {
        "research_run_id": research_run_id,
        "thread_id": event["thread_id"],
        "sequence": sequence,
        "stage": event["stage"],
        "status": event["status"],
        "timestamp": event["timestamp"],
        "message": event["message"],
        "metadata": event.get("metadata", {}),
    }


@router.post("/graph/query", response_model=GraphResearchResponse)
def query_research_graph(
    request: GraphResearchRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> GraphResearchResponse:
    paper_ids = list(dict.fromkeys(str(paper_id) for paper_id in request.paper_ids))
    missing_paper_ids = [
        paper_id for paper_id in paper_ids if db.get(Paper, paper_id) is None
    ]
    if missing_paper_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": "One or more papers were not found", "paper_ids": missing_paper_ids},
        )

    resources = getattr(http_request.app.state, "checkpointer_resources", None)
    if resources is None:
        raise RuntimeError("LangGraph checkpointer is not initialized")

    run_id = str(uuid4())
    run = ResearchRun(
        id=run_id,
        question=request.question,
        status="running",
        top_k=request.top_k,
        thread_id=run_id,
    )
    db.add(run)
    db.flush()
    for position, paper_id in enumerate(paper_ids):
        db.add(
            ResearchRunPaper(
                research_run_id=run_id,
                paper_id=paper_id,
                position=position,
            )
        )
    db.commit()

    thread_id = get_persisted_thread_id(db, run_id)
    initial_state = {
        "question": request.question,
        "thread_id": thread_id,
        "paper_ids": paper_ids,
        "top_k": request.top_k,
        "trace": [],
        "status": "pending",
        "error": None,
    }
    record_lifecycle_event(
        run_id,
        thread_id,
        "run_started",
        "Research run started",
        status="started",
        bind=_trace_bind(db),
    )
    try:
        result = invoke_research_run(db, run, initial_state, resources.saver)
    except Exception as error:
        db.rollback()
        run = db.get(ResearchRun, run_id)
        if run is None:
            raise RuntimeError("Persisted research run disappeared during execution") from error
        run.status = "failed"
        run.error = str(error)
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        record_lifecycle_event(
            run_id,
            thread_id,
            "error",
            "Research run execution failed",
            status="failed",
            metadata={"error": str(error)},
            bind=_trace_bind(db),
        )
        raise

    run.status = {
        "completed": "completed",
        "abstained": "abstained",
        "failed": "failed",
        "flagged": "cancelled",
    }.get(result.get("status"), "running")
    run.answer = result.get("draft_answer")
    run.answerable = result.get("answerable")
    run.error = result.get("error")
    run.abstention_reason = result.get("abstention_reason")
    if run.status in {"completed", "abstained", "failed", "cancelled"}:
        run.completed_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    if run.status in {"completed", "abstained", "failed", "cancelled"}:
        record_lifecycle_event(
            run_id,
            thread_id,
            "run_completed" if run.status != "failed" else "error",
            "Research run reached a terminal state",
            status="completed" if run.status != "failed" else "failed",
            metadata={"status": run.status},
            bind=_trace_bind(db),
        )
    pending_interrupts = result.pop("__interrupt__", [])
    if pending_interrupts:
        result["interrupts"] = [item.value for item in pending_interrupts]
        result["status"] = "awaiting_review"
    return GraphResearchResponse(**result, research_run_id=run_id)


@router.post("/graph/query/stream")
def query_research_graph_stream(
    request: GraphResearchRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    paper_ids = list(dict.fromkeys(str(item) for item in request.paper_ids))
    missing_paper_ids = [
        paper_id for paper_id in paper_ids if db.get(Paper, paper_id) is None
    ]
    if missing_paper_ids:
        raise HTTPException(
            status_code=404,
            detail={"message": "One or more papers were not found", "paper_ids": missing_paper_ids},
        )
    resources = getattr(http_request.app.state, "checkpointer_resources", None)
    if resources is None:
        raise HTTPException(status_code=503, detail="LangGraph checkpointer is not initialized")

    run_id = str(uuid4())
    run = ResearchRun(
        id=run_id,
        question=request.question,
        status="running",
        top_k=request.top_k,
        thread_id=run_id,
    )
    db.add(run)
    db.flush()
    for position, paper_id in enumerate(paper_ids):
        db.add(
            ResearchRunPaper(
                research_run_id=run_id,
                paper_id=paper_id,
                position=position,
            )
        )
    db.commit()
    bind = _trace_bind(db)
    started_event = record_lifecycle_event(
        run_id,
        run_id,
        "run_started",
        "Research run started",
        status="started",
        bind=bind,
    )

    async def generate():
        messages: Queue = Queue()

        def execute():
            result = None
            lifecycle_event = None
            try:
                with SessionLocal(bind=bind) as stream_db:
                    graph = build_research_graph(
                        stream_db,
                        checkpointer=resources.saver,
                    )
                    state = {
                        "question": request.question,
                        "thread_id": run_id,
                        "paper_ids": paper_ids,
                        "top_k": request.top_k,
                        "trace": [],
                        "status": "pending",
                        "error": None,
                    }
                    for kind, value in iter_graph_execution(
                        graph,
                        state,
                        {"configurable": {"thread_id": run_id}},
                        run_id,
                        bind=bind,
                    ):
                        if kind == "result":
                            result = value
                        else:
                            messages.put(("event", (kind, value)))
                    persisted_run = stream_db.get(ResearchRun, run_id)
                    if persisted_run is not None and result is not None:
                        persist_graph_result(persisted_run, result)
                        stream_db.commit()
                        if persisted_run.status in {
                            "completed",
                            "abstained",
                            "failed",
                            "cancelled",
                        }:
                            lifecycle_event = record_lifecycle_event(
                                run_id,
                                run_id,
                                "error" if persisted_run.status == "failed" else "run_completed",
                                "Research run reached a terminal state",
                                status="failed" if persisted_run.status == "failed" else "completed",
                                metadata={"status": persisted_run.status},
                                bind=bind,
                            )
            except Exception as error:
                with SessionLocal(bind=bind) as error_db:
                    failed_run = error_db.get(ResearchRun, run_id)
                    if failed_run is not None:
                        failed_run.status = "failed"
                        failed_run.error = str(error)
                        failed_run.completed_at = datetime.now(timezone.utc)
                        error_db.commit()
                lifecycle_event = record_lifecycle_event(
                    run_id,
                    run_id,
                    "error",
                    "Research run execution failed",
                    status="failed",
                    metadata={"error": str(error)},
                    bind=bind,
                )
                messages.put(("error", (str(error), lifecycle_event)))
            messages.put(("done", (result, lifecycle_event)))

        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="research-sse")
        future = executor.submit(execute)
        try:
            yield _sse(
                "run_started",
                {
                    "research_run_id": run_id,
                    "thread_id": run_id,
                    "sequence": started_event.get("sequence", 0) if started_event else 0,
                },
            )
            while True:
                kind, value = await anyio.to_thread.run_sync(messages.get)
                if kind == "event":
                    trace_type, event = value
                    yield _sse(
                        trace_type,
                        _trace_sse_payload(
                            run_id,
                            event.get("sequence", 0),
                            event,
                        ),
                    )
                elif kind == "error":
                    error_message, event = value
                    yield _sse(
                        "error",
                        {
                            "research_run_id": run_id,
                            "thread_id": run_id,
                            "sequence": event.get("sequence", 0) if event else 0,
                            "message": error_message,
                        },
                    )
                else:
                    result, lifecycle_event = value
                    if result is not None:
                        interrupts = result.pop("__interrupt__", [])
                        if interrupts:
                            result["interrupts"] = [
                                getattr(item, "value", item) for item in interrupts
                            ]
                            result["status"] = "awaiting_review"
                        if result.get("status") not in ("running", "awaiting_review"):
                            event_name = (
                                "error"
                                if result.get("status") == "failed"
                                else "run_completed"
                            )
                            yield _sse(
                                event_name,
                                {
                                    "research_run_id": run_id,
                                    "thread_id": run_id,
                                    "sequence": lifecycle_event.get("sequence", 0)
                                    if lifecycle_event
                                    else 0,
                                    "status": result.get("status"),
                                    "answerable": result.get("answerable"),
                                    "answer": result.get("draft_answer"),
                                    "error": result.get("error"),
                                },
                            )
                    break
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(future.result)
                await anyio.to_thread.run_sync(executor.shutdown, True)

    return ManagedStreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _resume_research_run_events(
    research_run_id: UUID,
    request: ResumeResearchRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    run = db.get(ResearchRun, str(research_run_id))
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research run not found",
        )
    if run.status != "running" or run.resume_token is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research run resume has already been claimed or is not resumable",
        )

    thread_id = run.thread_id
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Research run has no valid persisted thread_id",
        )
    try:
        UUID(thread_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Research run has no valid persisted thread_id",
        ) from error

    resources = getattr(http_request.app.state, "checkpointer_resources", None)
    if resources is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LangGraph checkpointer is not initialized",
        )

    config = {"configurable": {"thread_id": thread_id}}
    graph = build_research_graph(db, checkpointer=resources.saver)
    try:
        snapshot = graph.get_state(config)
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to restore the saved research checkpoint",
        ) from error

    if snapshot.values.get("thread_id") != thread_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Saved checkpoint identity does not match the research run",
        )

    if not any(
        isinstance(getattr(interrupt, "value", None), dict)
        and interrupt.value.get("type") == "human_review"
        for interrupt in snapshot.interrupts
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research run is not awaiting human review",
        )

    checkpoint_config = getattr(snapshot, "config", None) or {}
    configurable = checkpoint_config.get("configurable", {})
    checkpoint_ns = configurable.get("checkpoint_ns")
    checkpoint_id = configurable.get("checkpoint_id")
    resume_token = str(uuid4())
    claim = db.execute(
        update(ResearchRun)
        .where(
            ResearchRun.id == str(research_run_id),
            ResearchRun.status == "running",
            ResearchRun.resume_token.is_(None),
        )
        .values(resume_token=resume_token)
        .execution_options(synchronize_session=False)
    )
    if claim.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research run resume has already been claimed or is not resumable",
        )
    try:
        db.add(
            HumanCheckpointDecision(
                research_run_id=run.id,
                thread_id=thread_id,
                checkpoint_ns=checkpoint_ns,
                checkpoint_id=checkpoint_id,
                decision=request.decision,
                comment=request.feedback,
            )
        )
        db.commit()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to persist the research run resume decision",
        ) from error
    resume_started_event = record_lifecycle_event(
        run.id,
        thread_id,
        "run_started",
        "Persisted human decision is being applied",
        status="started",
        metadata={"phase": "resume", "decision": request.decision},
        bind=_trace_bind(db),
    )
    if resume_started_event is not None:
        yield "run_started", resume_started_event

    locked_run = db.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == run.id)
        .with_for_update()
    )
    if (
        locked_run is None
        or locked_run.resume_token != resume_token
    ):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research run resume is being handled by recovery",
        )
    if locked_run.status != "running":
        db.commit()
        yield "response", get_research_run(research_run_id, http_request, db)
        return

    try:
        locked_snapshot = graph.get_state(config)
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "The persisted decision remains available, but its checkpoint "
                "could not be revalidated for resume"
            ),
        ) from error
    if locked_snapshot.values.get("thread_id") != thread_id:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Saved checkpoint identity does not match the research run",
        )
    locked_interrupts = [
        item
        for item in locked_snapshot.interrupts
        if isinstance(getattr(item, "value", None), dict)
        and item.value.get("type") == "human_review"
    ]
    locked_configurable = (
        getattr(locked_snapshot, "config", None) or {}
    ).get("configurable", {})
    if (
        not locked_interrupts
        or locked_configurable.get("checkpoint_id") != checkpoint_id
        or locked_configurable.get("checkpoint_ns") != checkpoint_ns
    ):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The persisted decision is awaiting checkpoint recovery; "
                "the graph was not resumed a second time"
            ),
        )
    run = locked_run

    try:
        result = {}
        for kind, value in iter_graph_execution(
            graph,
            Command(
                resume={
                    "decision": request.decision,
                    "feedback": request.feedback,
                }
            ),
            config,
            run.id,
            bind=_trace_bind(db),
        ):
            if kind == "result":
                result = value
            else:
                yield kind, value
    except Exception as error:
        db.rollback()
        pending_run = db.scalar(
            select(ResearchRun)
            .where(
                ResearchRun.id == str(research_run_id),
                ResearchRun.status == "running",
                ResearchRun.resume_token == resume_token,
            )
            .with_for_update()
        )
        if pending_run is not None:
            pending_run.error = f"Research run recovery pending: {error}"
            try:
                db.commit()
            except Exception:
                db.rollback()
        record_lifecycle_event(
            run.id,
            thread_id,
            "error",
            "Graph resume failed; persisted decision remains recoverable",
            status="failed",
            metadata={"error": str(error)},
            bind=_trace_bind(db),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Unable to resume the saved research checkpoint; "
                "the persisted decision remains available for recovery"
            ),
        ) from error

    persist_graph_result(run, result)
    try:
        db.commit()
    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "The graph resumed but SQL result persistence failed; "
                "checkpoint state may have advanced and the resume claim "
                "remains consumed"
            ),
        ) from error
    if run.status in {"completed", "abstained", "failed", "cancelled"}:
        terminal_event = record_lifecycle_event(
            run.id,
            thread_id,
            "error" if run.status == "failed" else "run_completed",
            "Research run reached a terminal state",
            status="failed" if run.status == "failed" else "completed",
            metadata={"status": run.status},
            bind=_trace_bind(db),
        )
        if terminal_event is not None:
            yield (
                "error" if run.status == "failed" else "run_completed",
                terminal_event,
            )

    pending_interrupts = result.pop("__interrupt__", [])
    if pending_interrupts:
        result["interrupts"] = [item.value for item in pending_interrupts]
        result["status"] = "awaiting_review"
    yield "response", GraphResearchResponse(**result, research_run_id=run.id)


@router.post(
    "/runs/{research_run_id}/resume",
    response_model=GraphResearchResponse,
)
def resume_research_run(
    research_run_id: UUID,
    request: ResumeResearchRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> GraphResearchResponse:
    response = None
    for kind, value in _resume_research_run_events(
        research_run_id, request, http_request, db
    ):
        if kind == "response":
            response = value
    if response is None:
        raise RuntimeError("Resume completed without a research response")
    return response


@router.post("/runs/{research_run_id}/resume/stream")
def resume_research_run_stream(
    research_run_id: UUID,
    request: ResumeResearchRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    bind = _trace_bind(db)

    async def generate():
        messages: Queue = Queue()

        def resume():
            response = None
            failure = None
            with SessionLocal(bind=bind) as stream_db:
                try:
                    for kind, value in _resume_research_run_events(
                        research_run_id,
                        request,
                        http_request,
                        stream_db,
                    ):
                        if kind == "response":
                            response = value
                        else:
                            messages.put(("event", (kind, value)))
                except HTTPException as error:
                    failure = error.detail
                except Exception as error:
                    failure = str(error)
                if failure is not None:
                    run = stream_db.get(ResearchRun, str(research_run_id))
                    if run is not None and run.resume_token is not None and run.thread_id:
                        record_lifecycle_event(
                            run.id,
                            run.thread_id,
                            "error",
                            "Resume stream failed; persisted decision remains recoverable",
                            status="failed",
                            metadata={"error": str(failure), "phase": "resume"},
                            bind=bind,
                        )
            if failure is not None:
                messages.put(("error", failure))
            messages.put(("done", response))

        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="research-resume-sse")
        future = executor.submit(resume)
        try:
            while True:
                kind, value = await anyio.to_thread.run_sync(messages.get)
                if kind == "event":
                    event_name, event = value
                    yield _sse(
                        event_name,
                        _trace_sse_payload(
                            str(research_run_id),
                            event.get("sequence", 0),
                            event,
                        ),
                    )
                elif kind == "error":
                    yield _sse(
                        "error",
                        {"research_run_id": str(research_run_id), "message": str(value)},
                    )
                else:
                    response = value
                    break
        finally:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(future.result)
                await anyio.to_thread.run_sync(executor.shutdown, True)

    return ManagedStreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/runs/{research_run_id}",
    response_model=GraphResearchResponse,
)
def get_research_run(
    research_run_id: UUID,
    http_request: Request,
    db: Session = Depends(get_db),
) -> GraphResearchResponse:
    run = db.get(ResearchRun, str(research_run_id))
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research run not found",
        )
    thread_id = run.thread_id
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Research run has no valid persisted thread_id",
        )

    resources = getattr(http_request.app.state, "checkpointer_resources", None)
    if resources is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LangGraph checkpointer is not initialized",
        )

    config = {"configurable": {"thread_id": thread_id}}
    graph = build_research_graph(db, checkpointer=resources.saver)
    try:
        snapshot = graph.get_state(config)
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to restore the saved research checkpoint",
        ) from error
    if snapshot.values.get("thread_id") != thread_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Saved checkpoint identity does not match the research run",
        )

    result = dict(snapshot.values)
    if snapshot.interrupts:
        result["interrupts"] = [item.value for item in snapshot.interrupts]
        result["status"] = (
            "awaiting_review" if run.resume_token is None else run.status
        )
    else:
        result["status"] = (
            "flagged" if run.status == "cancelled" else run.status
        )
    result["error"] = run.error or result.get("error")
    return GraphResearchResponse(**result, research_run_id=run.id)


def invoke_research_run(
    db: Session,
    run: ResearchRun,
    initial_state: dict,
    checkpointer: BaseCheckpointSaver,
) -> dict:
    thread_id = get_persisted_thread_id(db, run.id)
    config = {"configurable": {"thread_id": thread_id}}
    graph = build_research_graph(db, checkpointer=checkpointer)
    state = {**initial_state, "thread_id": thread_id}
    result = {}
    for kind, value in iter_graph_execution(
        graph,
        state,
        config,
        run.id,
        bind=_trace_bind(db),
    ):
        if kind == "result":
            result = value
    return result


def get_persisted_thread_id(db: Session, research_run_id: str) -> str:
    persisted_run = db.get(ResearchRun, research_run_id)
    if persisted_run is None:
        raise ValueError("Persisted research run no longer exists")
    thread_id = persisted_run.thread_id
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("Research run has no valid persisted thread_id")
    try:
        UUID(thread_id)
    except ValueError as error:
        raise ValueError("Research run has no valid persisted thread_id") from error
    return thread_id


@router.get("/runs", response_model=list[ResearchRunSummary])
def list_research_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ResearchRunSummary]:
    runs = db.scalars(
        select(ResearchRun)
        .order_by(ResearchRun.created_at.desc(), ResearchRun.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        ResearchRunSummary(
            research_run_id=run.id,
            question=run.question,
            status="flagged" if run.status == "cancelled" else run.status,
            answer=run.answer,
            answerable=run.answerable,
            thread_id=run.thread_id,
            created_at=run.created_at,
            updated_at=run.updated_at,
            completed_at=run.completed_at,
        )
        for run in runs
    ]


@router.get(
    "/runs/{research_run_id}/trace",
    response_model=ResearchTraceResponse,
)
def get_research_trace(
    research_run_id: UUID,
    after_sequence: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ResearchTraceResponse:
    run = db.get(ResearchRun, str(research_run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Research run not found")
    return ResearchTraceResponse(
        research_run_id=run.id,
        thread_id=run.thread_id,
        events=list_trace_events(db, run.id, after_sequence=after_sequence),
    )