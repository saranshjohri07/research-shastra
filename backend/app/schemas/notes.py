from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class NoteCreateRequest(BaseModel):
    content: str = Field(min_length=1)
    paper_id: str | None = None
    chunk_id: str | None = None
    conversation_id: str | None = None
    research_run_id: str | None = None

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content cannot be blank")
        return value

    @model_validator(mode="after")
    def require_context(self):
        if not any(
            (
                self.paper_id,
                self.chunk_id,
                self.conversation_id,
                self.research_run_id,
            )
        ):
            raise ValueError("At least one note context reference is required")
        if self.chunk_id and not self.paper_id:
            raise ValueError("paper_id is required when chunk_id is provided")
        return self


class NoteUpdateRequest(BaseModel):
    content: str | None = Field(default=None, min_length=1)
    paper_id: str | None = None
    chunk_id: str | None = None
    conversation_id: str | None = None
    research_run_id: str | None = None

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("content cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("content cannot be blank")
        return value


class NoteResponse(BaseModel):
    id: str
    content: str
    paper_id: str | None
    chunk_id: str | None
    conversation_id: str | None
    research_run_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
