import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, StringConstraints
from pydantic import Field as SchemaField
from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class RepairRole(StrEnum):
    STUDENT = "student"
    ADMIN = "admin"
    WORKER = "worker"


class RepairStatus(StrEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    WORKING = "working"
    COMPLETED = "completed"


class RepairCategory(StrEnum):
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    FURNITURE = "furniture"
    ACCESS = "access"
    NETWORK = "network"
    OTHER = "other"


class UserRepairRole(SQLModel, table=True):
    __tablename__ = "user_repair_role"

    user_id: uuid.UUID = Field(
        foreign_key="user.id", primary_key=True, ondelete="CASCADE"
    )
    role: str


class RepairTicket(SQLModel, table=True):
    __tablename__ = "repair_ticket"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    student_id: uuid.UUID = Field(foreign_key="user.id", index=True)
    worker_id: uuid.UUID | None = Field(default=None, foreign_key="user.id", index=True)
    location: str
    category: str
    description: str
    discovered_at: str | None = None
    status: str = RepairStatus.PENDING
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


class RepairEvent(SQLModel, table=True):
    __tablename__ = "repair_event"

    id: int | None = Field(default=None, primary_key=True)
    ticket_id: uuid.UUID = Field(foreign_key="repair_ticket.id", index=True)
    actor_id: uuid.UUID = Field(foreign_key="user.id")
    status: str
    created_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )


EMBEDDING_DIMENSIONS = 1024


class KnowledgeChunk(SQLModel, table=True):
    __tablename__ = "repair_knowledge_chunk"

    id: str = Field(primary_key=True)
    title: str
    section: str
    text: str
    topic: str = "maintenance"
    embedding: list[float] = Field(
        sa_column=Column(Vector(EMBEDDING_DIMENSIONS), nullable=False)
    )


Location = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]
DiscoveryTime = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class RepairCreate(BaseModel):
    location: Location
    category: RepairCategory
    description: Description
    discovered_at: DiscoveryTime | None = None


class RepairDraft(BaseModel):
    location: Location | None = SchemaField(
        description="明确给出的楼栋、房间或公共区域，缺失时为 null"
    )
    category: RepairCategory = SchemaField(description="故障类别，信息不足时使用 other")
    description: Description = SchemaField(
        description="只写故障现象，省略已单独填入地点和时间字段的信息"
    )
    discovered_at: DiscoveryTime | None = SchemaField(
        description="故障开始或发现的时间短语，如昨晚，缺失时为 null"
    )


class RepairView(RepairCreate):
    id: uuid.UUID
    status: RepairStatus
    worker_id: uuid.UUID | None
    created_at: datetime


class RepairEventView(BaseModel):
    status: RepairStatus
    actor: str
    created_at: datetime


class RepairDetail(RepairView):
    worker_name: str | None
    events: list[RepairEventView]


class RepairList(BaseModel):
    tickets: list[RepairView]


class AssignRepair(BaseModel):
    worker_id: uuid.UUID


class UpdateRepairStatus(BaseModel):
    status: RepairStatus


class RepairProfile(BaseModel):
    name: str
    role: RepairRole
    assistant_mode: str


class RepairWorker(BaseModel):
    id: uuid.UUID
    name: str


class AssistRequest(BaseModel):
    text: Description


class Citation(BaseModel):
    id: str
    title: str
    section: str
    excerpt: str


class KnowledgeAnswer(BaseModel):
    answer: str
    citations: list[Citation]


class AssistResponse(KnowledgeAnswer):
    draft: RepairDraft
    mode: str
