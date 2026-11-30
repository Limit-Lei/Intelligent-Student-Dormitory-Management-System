from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlmodel import col, select

from app.api.deps import CurrentUser, RoleDep, SessionDep, require_role
from app.api.routes.dorms import (
    AdminDep,
    get_bed_for_update,
    is_occupied,
    persist,
    require_record,
)
from app.dorm_data import bed_labels, current_stay
from app.dorm_models import DormBed, DormBuilding, DormRoom, DormStay
from app.models import User
from app.repair_models import RepairRole, utc_now
from app.transfer_models import (
    AvailableBed,
    DormTransfer,
    RejectTransfer,
    TransferInput,
    TransferStatus,
    TransferView,
)

router = APIRouter(prefix="/dorm-transfers", tags=["dorm-transfers"])
TARGET_UNAVAILABLE = "目标床位已不可分配，原床位和申请状态保持不变。"


def view(transfer: DormTransfer, student: User) -> TransferView:
    return TransferView(
        id=transfer.id,
        target_bed_id=transfer.target_bed_id,
        student_name=student.full_name or student.email,
        source_location=transfer.source_location,
        target_location=transfer.target_location,
        reason=transfer.reason,
        status=TransferStatus(transfer.status),
        submitted_at=transfer.submitted_at,
        resolved_at=transfer.resolved_at,
        note=transfer.note,
        new_stay_id=transfer.new_stay_id,
    )


def display_bed(parts: tuple[str, str, str]) -> str:
    building, room, bed = parts
    return f"{building}{room} · {bed} 号床"


def pending_transfer(
    session: SessionDep, transfer_id: UUID, *, student_id: UUID | None = None
) -> DormTransfer:
    query = select(DormTransfer).where(DormTransfer.id == transfer_id)
    if student_id is not None:
        query = query.where(DormTransfer.student_id == student_id)
    transfer = session.exec(query.with_for_update()).one_or_none()
    if transfer is None:
        raise HTTPException(status_code=404, detail="未找到调宿申请。")
    if transfer.status != TransferStatus.PENDING:
        raise HTTPException(status_code=409, detail="该申请已处理，请刷新列表。")
    return transfer


def resolve(
    transfer: DormTransfer,
    status: TransferStatus,
    actor_id: UUID,
    *,
    timestamp: datetime | None = None,
    note: str | None = None,
) -> None:
    transfer.status = status
    transfer.resolved_by = actor_id
    transfer.resolved_at = timestamp if timestamp is not None else utc_now()
    transfer.note = note


@router.get("/available")
def list_available_beds(
    session: SessionDep, student: CurrentUser, role: RoleDep
) -> list[AvailableBed]:
    require_role(role, RepairRole.STUDENT)
    if current_stay(session, student.id) is None:
        return []
    occupied = select(DormStay.bed_id).where(col(DormStay.ended_at).is_(None))
    rows = session.exec(
        select(DormBed.id, DormBuilding.name, DormRoom.number, DormBed.number)
        .select_from(DormBed)
        .join(DormRoom, col(DormRoom.id) == col(DormBed.room_id))
        .join(DormBuilding, col(DormBuilding.id) == col(DormRoom.building_id))
        .where(col(DormBed.active).is_(True), col(DormBed.id).not_in(occupied))
        .order_by(
            col(DormBuilding.name),
            col(DormRoom.number),
            col(DormBed.number),
            col(DormBed.id),
        )
    )
    return [
        AvailableBed(
            bed_id=bed_id, building_name=building, room_number=room, bed_number=bed
        )
        for bed_id, building, room, bed in rows
    ]


@router.get("/mine")
def my_transfers(
    session: SessionDep, student: CurrentUser, role: RoleDep
) -> list[TransferView]:
    require_role(role, RepairRole.STUDENT)
    transfers = session.exec(
        select(DormTransfer)
        .where(DormTransfer.student_id == student.id)
        .order_by(col(DormTransfer.submitted_at).desc(), col(DormTransfer.id))
    )
    return [view(transfer, student) for transfer in transfers]


@router.get("/")
def review_transfers(session: SessionDep, _admin: AdminDep) -> list[TransferView]:
    rows = session.exec(
        select(DormTransfer, User)
        .join(User, col(User.id) == col(DormTransfer.student_id))
        .order_by(col(DormTransfer.submitted_at).desc(), col(DormTransfer.id))
    )
    return [view(transfer, student) for transfer, student in rows]


@router.post("/", status_code=201)
def submit_transfer(
    payload: TransferInput, session: SessionDep, student: CurrentUser, role: RoleDep
) -> TransferView:
    require_role(role, RepairRole.STUDENT)
    # Serialize changes affecting this student's original stay with approval and checkout.
    source = current_stay(session, student.id, lock=True)
    if source is None:
        raise HTTPException(
            status_code=409, detail="只有当前已入住的学生可以申请调宿。"
        )
    if source.bed_id == payload.target_bed_id:
        raise HTTPException(status_code=409, detail="请选择与当前床位不同的目标床位。")
    target = require_record(session, DormBed, payload.target_bed_id)
    if not target.active or is_occupied(session, target.id):
        raise HTTPException(status_code=409, detail="目标床位已不可分配，请重新选择。")
    transfer = DormTransfer(
        student_id=student.id,
        source_stay_id=source.id,
        target_bed_id=target.id,
        source_location=display_bed(bed_labels(session, source.bed_id)),
        target_location=display_bed(bed_labels(session, target.id)),
        reason=payload.reason,
    )
    persist(session, transfer)
    return view(transfer, student)


@router.post("/{transfer_id}/withdraw")
def withdraw_transfer(
    transfer_id: UUID, session: SessionDep, student: CurrentUser, role: RoleDep
) -> TransferView:
    require_role(role, RepairRole.STUDENT)
    transfer = pending_transfer(session, transfer_id, student_id=student.id)
    resolve(transfer, TransferStatus.WITHDRAWN, student.id)
    persist(session, transfer)
    return view(transfer, student)


@router.post("/{transfer_id}/reject")
def reject_transfer(
    transfer_id: UUID,
    payload: RejectTransfer,
    session: SessionDep,
    admin: CurrentUser,
    _admin: AdminDep,
) -> TransferView:
    transfer = pending_transfer(session, transfer_id)
    student = require_record(session, User, transfer.student_id)
    resolve(transfer, TransferStatus.REJECTED, admin.id, note=payload.note)
    persist(session, transfer)
    return view(transfer, student)


@router.post("/{transfer_id}/approve")
def approve_transfer(
    transfer_id: UUID, session: SessionDep, admin: CurrentUser, _admin: AdminDep
) -> TransferView:
    source_stay_id = session.exec(
        select(DormTransfer.source_stay_id).where(DormTransfer.id == transfer_id)
    ).one_or_none()
    if source_stay_id is None:
        raise HTTPException(status_code=404, detail="未找到调宿申请。")

    # Use the same order as checkout: lock the stay before locking its application.
    source = session.exec(
        select(DormStay).where(DormStay.id == source_stay_id).with_for_update()
    ).one()
    transfer = pending_transfer(session, transfer_id)
    if source.ended_at is not None:
        raise HTTPException(status_code=409, detail="原入住已结束，无法办理换床。")
    target = get_bed_for_update(session, transfer.target_bed_id)
    if not target.active or is_occupied(session, target.id):
        raise HTTPException(status_code=409, detail=TARGET_UNAVAILABLE)

    student = require_record(session, User, transfer.student_id)
    building, room, bed = bed_labels(session, target.id)
    timestamp = utc_now()
    source.ended_at = timestamp
    source.ended_by = admin.id
    session.add(source)
    # Release the active-student index entry before inserting the new stay in this transaction.
    session.flush()
    new_stay = DormStay(
        student_id=transfer.student_id,
        bed_id=target.id,
        started_by=admin.id,
        building_name=building,
        room_number=room,
        bed_number=bed,
        started_at=timestamp,
    )
    session.add(new_stay)
    session.flush()
    transfer.new_stay_id = new_stay.id
    resolve(transfer, TransferStatus.APPROVED, admin.id, timestamp=timestamp)
    persist(session, transfer)
    return view(transfer, student)
