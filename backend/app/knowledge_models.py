from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from pydantic import Field as InputField
from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from app.repair_models import utc_now

KnowledgeTopic = Literal["maintenance", "policy"]


class KnowledgeDraft(BaseModel):
    title: str = InputField(min_length=1, max_length=160)
    topic: KnowledgeTopic
    markdown: str = InputField(max_length=40_000)


class KnowledgeEdit(KnowledgeDraft):
    revision: int = InputField(ge=1)


class KnowledgeRevision(BaseModel):
    revision: int = InputField(ge=1)


class RetrievalInput(BaseModel):
    topic: KnowledgeTopic
    question: str = InputField(min_length=1, max_length=1000)


class KnowledgeDocument(SQLModel, table=True):
    __tablename__ = "knowledge_document"

    id: str = Field(primary_key=True)
    title: str
    topic: str
    markdown: str
    revision: int = 1
    updated_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    published_title: str | None = None
    published_topic: str | None = None
    published_markdown: str | None = None
    published_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    active: bool = False
    job_id: UUID | None = None
    error: str | None = None


class RetrievalHit(BaseModel):
    id: str
    title: str
    section: str
    text: str
    similarity: float
    included: bool
    filtered_reason: str | None
