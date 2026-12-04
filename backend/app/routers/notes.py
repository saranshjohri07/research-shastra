from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import (
    Chunk,
    Conversation,
    ConversationPaper,
    Note,
    Paper,
    ResearchRun,
    ResearchRunPaper,
)
from ..db.session import get_db
from ..schemas.notes import NoteCreateRequest, NoteResponse, NoteUpdateRequest


router = APIRouter(prefix="/notes", tags=["notes"])


def _validate_references(
    db: Session,
    *,
    paper_id: str | None,
    chunk_id: str | None,
    conversation_id: str | None,
    research_run_id: str | None,
) -> None:
    if not any((paper_id, chunk_id, conversation_id, research_run_id)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one note context reference is required",
        )
    paper = db.get(Paper, paper_id) if paper_id else None
    conversation = db.get(Conversation, conversation_id) if conversation_id else None
    run = db.get(ResearchRun, research_run_id) if research_run_id else None
    chunk = db.get(Chunk, chunk_id) if chunk_id else None
    for label, value, row in (
        ("paper", paper_id, paper),
        ("conversation", conversation_id, conversation),
        ("research run", research_run_id, run),
        ("chunk", chunk_id, chunk),
    ):
        if value and row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Referenced {label} was not found",
            )
    if chunk_id and not paper_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="paper_id is required when chunk_id is provided",
        )
    if chunk is not None and chunk.paper_id != paper_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Chunk does not belong to the referenced paper",
        )
    if conversation is not None and paper_id:
        paper_is_linked = conversation.paper_id == paper_id or db.scalar(
            select(ConversationPaper.conversation_id).where(
                ConversationPaper.conversation_id == conversation_id,
                ConversationPaper.paper_id == paper_id,
            )
        ) is not None
        if not paper_is_linked:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Paper is not associated with the referenced conversation",
            )
    if run is not None and conversation_id and run.conversation_id != conversation_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Research run is not associated with the referenced conversation",
        )
    if run is not None and paper_id:
        run_has_paper = db.scalar(
            select(ResearchRunPaper.research_run_id).where(
                ResearchRunPaper.research_run_id == research_run_id,
                ResearchRunPaper.paper_id == paper_id,
            )
        ) is not None
        if not run_has_paper:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Paper is not associated with the referenced research run",
            )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def create_note(
    request: NoteCreateRequest,
    db: Session = Depends(get_db),
) -> NoteResponse:
    _validate_references(db, **request.model_dump(exclude={"content"}))
    note = Note(**request.model_dump())
    db.add(note)
    db.commit()
    db.refresh(note)
    return NoteResponse.model_validate(note)


@router.get("", response_model=list[NoteResponse])
def list_notes(
    paper_id: str | None = None,
    chunk_id: str | None = None,
    conversation_id: str | None = None,
    research_run_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[NoteResponse]:
    statement = select(Note)
    for field, value in (
        (Note.paper_id, paper_id),
        (Note.chunk_id, chunk_id),
        (Note.conversation_id, conversation_id),
        (Note.research_run_id, research_run_id),
    ):
        if value is not None:
            statement = statement.where(field == value)
    notes = db.scalars(
        statement.order_by(Note.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return [NoteResponse.model_validate(note) for note in notes]


@router.get("/{note_id}", response_model=NoteResponse)
def get_note(note_id: str, db: Session = Depends(get_db)) -> NoteResponse:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return NoteResponse.model_validate(note)


@router.patch("/{note_id}", response_model=NoteResponse)
def update_note(
    note_id: str,
    request: NoteUpdateRequest,
    db: Session = Depends(get_db),
) -> NoteResponse:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    updates = request.model_dump(exclude_unset=True)
    context = {
        "paper_id": note.paper_id,
        "chunk_id": note.chunk_id,
        "conversation_id": note.conversation_id,
        "research_run_id": note.research_run_id,
    }
    context.update({key: value for key, value in updates.items() if key != "content"})
    _validate_references(db, **context)
    for key, value in updates.items():
        setattr(note, key, value)
    db.commit()
    db.refresh(note)
    return NoteResponse.model_validate(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: str, db: Session = Depends(get_db)) -> Response:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
