from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel, col, select

from app.api.deps import CurrentUser, RoleDep, SessionDep, require_role, role_for_user
from app.dorm_data import bed_labels, current_stay, stay_view
from app.dorm_models import (
    AssignStay,
    BedInput,
    BedUpdate,
    BedView,
    BuildingInput,
    BuildingView,
    DormBed,
    DormBuilding,
    DormRoom,
    DormStay,
    DormStudent,
    MyResidence,
    RoomInput,
    RoomLabel,
    RoomView,
    StayView,
)
from app.models import User
from app.repair_models import RepairRole, UserRepairRole, utc_now
from app.transfer_models import PENDING_INDEX, DormTransfer, TransferStatus

router = APIRouter(prefix="/dorms", tags=["dorms"])


def require_admin(role: RoleDep) -> None:
    require_role(role, RepairRole.ADMIN)


AdminDep = Annotated[None, Depends(require_admin)]


def require_record[T: SQLModel](
    session: SessionDep, model: type[T], record_id: UUID
) -> T:
    record = session.get(model, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="未找到对应记录。")
    return record


CONFLICT_MESSAGES = {
    "uq_dorm_building_name": "该楼栋名称已存在。",
    "uq_dorm_room_number": "该楼栋下已有这个房号。",
    "uq_dorm_bed_number": "该房间下已有这个床号。",
    "uq_active_dorm_stay_student": "该学生已有有效入住记录。",
    "uq_active_dorm_stay_bed": "该床位已被分配。",
    PENDING_INDEX: "你已有一条待审核的调宿申请。",
}


def persist(session: SessionDep, record: SQLModel) -> None:
    session.add(record)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        diagnostic = getattr(exc.orig, "diag", None)
        constraint = getattr(diagnostic, "constraint_name", "")
        if constraint in CONFLICT_MESSAGES:
            raise HTTPException(
                status_code=409, detail=CONFLICT_MESSAGES[constraint]
            ) from exc
        raise


def get_bed_for_update(session: SessionDep, bed_id: UUID) -> DormBed:
    bed = session.exec(
        select(DormBed).where(DormBed.id == bed_id).with_for_update()
    ).one_or_none()
    if bed is None:
        raise HTTPException(status_code=404, detail="未找到床位。")
    return bed


def is_occupied(session: SessionDep, bed_id: UUID) -> bool:
    return (
        session.exec(
            select(DormStay.id).where(
                DormStay.bed_id == bed_id, col(DormStay.ended_at).is_(None)
            )
        ).first()
        is not None
    )


def view_bed(bed: DormBed, occupied: bool = False) -> BedView:
    return BedView(
        id=bed.id,
        room_id=bed.room_id,
        number=bed.number,
        active=bed.active,
        occupied=occupied,
    )


@router.get("/me")
def read_my_residence(
    session: SessionDep, user: CurrentUser, role: RoleDep
) -> MyResidence:
    require_role(role, RepairRole.STUDENT)
    stay = current_stay(session, user.id)
    return MyResidence(stay=stay_view(stay, user, session=session) if stay else None)


@router.get("/catalog")
def read_catalog(session: SessionDep, _admin: AdminDep) -> list[BuildingView]:
    active_beds = set(
        session.exec(select(DormStay.bed_id).where(col(DormStay.ended_at).is_(None)))
    )
    beds_by_room: dict[UUID, list[BedView]] = defaultdict(list)
    for bed in session.exec(
        select(DormBed).order_by(col(DormBed.number), col(DormBed.id))
    ):
        beds_by_room[bed.room_id].append(view_bed(bed, bed.id in active_beds))
    rooms_by_building: dict[UUID, list[RoomView]] = defaultdict(list)
    for room in session.exec(
        select(DormRoom).order_by(col(DormRoom.number), col(DormRoom.id))
    ):
        rooms_by_building[room.building_id].append(
            RoomView(
                id=room.id,
                building_id=room.building_id,
                number=room.number,
                beds=beds_by_room[room.id],
            )
        )
    return [
        BuildingView(
            id=building.id, name=building.name, rooms=rooms_by_building[building.id]
        )
        for building in session.exec(
            select(DormBuilding).order_by(col(DormBuilding.name), col(DormBuilding.id))
        )
    ]


@router.post("/buildings", status_code=201)
def create_building(
    payload: BuildingInput, session: SessionDep, _admin: AdminDep
) -> BuildingView:
    building = DormBuilding(name=payload.name)
    persist(session, building)
    return BuildingView(id=building.id, name=building.name, rooms=[])


@router.patch("/buildings/{building_id}", status_code=204)
def update_building(
    building_id: UUID, payload: BuildingInput, session: SessionDep, _admin: AdminDep
) -> None:
    building = require_record(session, DormBuilding, building_id)
    building.name = payload.name
    persist(session, building)


@router.post("/rooms", status_code=201)
def create_room(payload: RoomInput, session: SessionDep, _admin: AdminDep) -> RoomView:
    require_record(session, DormBuilding, payload.building_id)
    room = DormRoom(building_id=payload.building_id, number=payload.number)
    persist(session, room)
    return RoomView(
        id=room.id, building_id=room.building_id, number=room.number, beds=[]
    )


@router.patch("/rooms/{room_id}", status_code=204)
def update_room(
    room_id: UUID, payload: RoomLabel, session: SessionDep, _admin: AdminDep
) -> None:
    room = require_record(session, DormRoom, room_id)
    room.number = payload.number
    persist(session, room)


@router.post("/beds", status_code=201)
def create_bed(payload: BedInput, session: SessionDep, _admin: AdminDep) -> BedView:
    require_record(session, DormRoom, payload.room_id)
    bed = DormBed(room_id=payload.room_id, number=payload.number)
    persist(session, bed)
    return view_bed(bed)


@router.patch("/beds/{bed_id}")
def update_bed(
    bed_id: UUID, payload: BedUpdate, session: SessionDep, _admin: AdminDep
) -> BedView:
    bed = get_bed_for_update(session, bed_id)
    occupied = is_occupied(session, bed.id)
    if payload.active is False and occupied:
        raise HTTPException(status_code=409, detail="请先结束当前入住，再停用该床位。")
    if payload.number is not None:
        bed.number = payload.number
    if payload.active is not None:
        bed.active = payload.active
    persist(session, bed)
    return view_bed(bed, occupied)


@router.get("/students")
def read_students(session: SessionDep, _admin: AdminDep) -> list[DormStudent]:
    users = session.exec(
        select(User, UserRepairRole)
        .outerjoin(UserRepairRole, col(User.id) == col(UserRepairRole.user_id))
        .where(col(User.is_active).is_(True))
        .order_by(col(User.full_name), col(User.email))
    )
    placed = set(
        session.exec(
            select(DormStay.student_id).where(col(DormStay.ended_at).is_(None))
        )
    )
    return [
        DormStudent(
            id=user.id,
            name=user.full_name or user.email,
            email=user.email,
            has_stay=user.id in placed,
        )
        for user, assigned_role in users
        if (
            assigned_role.role == RepairRole.STUDENT
            if assigned_role
            else not user.is_superuser
        )
    ]


@router.get("/stays")
def list_stays(session: SessionDep, _admin: AdminDep) -> list[StayView]:
    rows = session.exec(
        select(DormStay, User)
        .join(User, col(User.id) == col(DormStay.student_id))
        .order_by(col(DormStay.started_at).desc(), col(DormStay.id))
    )
    return [stay_view(stay, student, session=session) for stay, student in rows]


@router.post("/stays", status_code=201)
def assign_stay(
    payload: AssignStay, session: SessionDep, admin: CurrentUser, _admin: AdminDep
) -> StayView:
    student = require_record(session, User, payload.student_id)
    if not student.is_active or role_for_user(session, student) != RepairRole.STUDENT:
        raise HTTPException(status_code=422, detail="请选择有效的学生账号。")

    bed = get_bed_for_update(session, payload.bed_id)
    if not bed.active:
        raise HTTPException(status_code=409, detail="该床位已停用。")
    if is_occupied(session, bed.id):
        raise HTTPException(
            status_code=409, detail=CONFLICT_MESSAGES["uq_active_dorm_stay_bed"]
        )
    if current_stay(session, student.id):
        raise HTTPException(
            status_code=409, detail=CONFLICT_MESSAGES["uq_active_dorm_stay_student"]
        )

    building_name, room_number, bed_number = bed_labels(session, bed.id)
    stay = DormStay(
        student_id=student.id,
        bed_id=bed.id,
        started_by=admin.id,
        building_name=building_name,
        room_number=room_number,
        bed_number=bed_number,
    )
    persist(session, stay)
    return stay_view(stay, student)


@router.post("/stays/{stay_id}/end")
def end_stay(
    stay_id: UUID, session: SessionDep, admin: CurrentUser, _admin: AdminDep
) -> StayView:
    stay = session.exec(
        select(DormStay).where(DormStay.id == stay_id).with_for_update()
    ).one_or_none()
    if not stay:
        raise HTTPException(status_code=404, detail="未找到入住记录。")
    if stay.ended_at is not None:
        raise HTTPException(status_code=409, detail="这条入住记录已结束。")
    student = require_record(session, User, stay.student_id)
    timestamp = utc_now()
    stay.ended_at = timestamp
    stay.ended_by = admin.id
    session.exec(
        update(DormTransfer)
        .where(
            col(DormTransfer.source_stay_id) == stay.id,
            col(DormTransfer.status) == TransferStatus.PENDING,
        )
        .values(
            status=TransferStatus.INVALIDATED,
            note="原入住已结束，调宿申请失效。",
            resolved_at=timestamp,
            resolved_by=admin.id,
        )
    )
    persist(session, stay)
    return stay_view(stay, student)
