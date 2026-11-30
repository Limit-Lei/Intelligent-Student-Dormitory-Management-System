import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, StringConstraints
from sqlalchemy import DateTime, Index, text
from sqlmodel import Field, SQLModel

from app.repair_models import utc_now

TransferReason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
PENDING_INDEX = "uq_pending_dorm_transfer_student"


class TransferStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    INVALIDATED = "invalidated"


class DormTransfer(SQLModel, table=True):
    __tablename__ = "dorm_transfer"
    __table_args__ = (
        Index(
            PENDING_INDEX,
            "student_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    student_id: uuid.UUID = Field(foreign_key="user.id", index=True)
    source_stay_id: uuid.UUID = Field(foreign_key="dorm_stay.id", index=True)
    target_bed_id: uuid.UUID = Field(foreign_key="dorm_bed.id")
    new_stay_id: uuid.UUID | None = Field(default=None, foreign_key="dorm_stay.id")
    source_location: str
    target_location: str
    reason: str
    status: str = TransferStatus.PENDING
    submitted_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    resolved_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    resolved_by: uuid.UUID | None = Field(default=None, foreign_key="user.id")
    note: str | None = None


class TransferInput(BaseModel):
    target_bed_id: uuid.UUID
    reason: TransferReason


class RejectTransfer(BaseModel):
    note: TransferReason


class AvailableBed(BaseModel):
    bed_id: uuid.UUID
    building_name: str
    room_number: str
    bed_number: str


class TransferView(TransferInput):
    id: uuid.UUID
    student_name: str
    source_location: str
    target_location: str
    status: TransferStatus
    submitted_at: datetime
    resolved_at: datetime | None
    note: str | None
    new_stay_id: uuid.UUID | None
