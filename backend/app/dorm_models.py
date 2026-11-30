import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints
from sqlalchemy import DateTime, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

from app.repair_models import utc_now

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]


class DormBuilding(SQLModel, table=True):
    __tablename__ = "dorm_building"
    __table_args__ = (UniqueConstraint("name", name="uq_dorm_building_name"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str


class DormRoom(SQLModel, table=True):
    __tablename__ = "dorm_room"
    __table_args__ = (
        UniqueConstraint("building_id", "number", name="uq_dorm_room_number"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    building_id: uuid.UUID = Field(foreign_key="dorm_building.id")
    number: str


class DormBed(SQLModel, table=True):
    __tablename__ = "dorm_bed"
    __table_args__ = (UniqueConstraint("room_id", "number", name="uq_dorm_bed_number"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    room_id: uuid.UUID = Field(foreign_key="dorm_room.id")
    number: str
    active: bool = True


class DormStay(SQLModel, table=True):
    __tablename__ = "dorm_stay"
    __table_args__ = (
        Index(
            "uq_active_dorm_stay_student",
            "student_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        Index(
            "uq_active_dorm_stay_bed",
            "bed_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    student_id: uuid.UUID = Field(foreign_key="user.id")
    bed_id: uuid.UUID = Field(foreign_key="dorm_bed.id")
    building_name: str
    room_number: str
    bed_number: str
    started_at: datetime = Field(
        default_factory=utc_now, sa_type=DateTime(timezone=True)
    )
    ended_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    started_by: uuid.UUID = Field(foreign_key="user.id")
    ended_by: uuid.UUID | None = Field(default=None, foreign_key="user.id")


class BuildingInput(BaseModel):
    name: Label


class RoomLabel(BaseModel):
    number: Label


class RoomInput(RoomLabel):
    building_id: uuid.UUID


class BedInput(RoomLabel):
    room_id: uuid.UUID


class BedUpdate(BaseModel):
    number: Label | None = None
    active: bool | None = None


class BedView(BedInput):
    id: uuid.UUID
    active: bool
    occupied: bool


class RoomView(RoomInput):
    id: uuid.UUID
    beds: list[BedView]


class BuildingView(BuildingInput):
    id: uuid.UUID
    rooms: list[RoomView]


class AssignStay(BaseModel):
    student_id: uuid.UUID
    bed_id: uuid.UUID


class StayView(AssignStay):
    id: uuid.UUID
    student_name: str
    building_name: str
    room_number: str
    bed_number: str
    location: str
    started_at: datetime
    ended_at: datetime | None


class MyResidence(BaseModel):
    stay: StayView | None


class DormStudent(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    has_stay: bool
