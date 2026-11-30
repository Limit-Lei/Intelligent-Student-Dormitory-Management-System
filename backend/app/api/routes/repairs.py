import uuid

from fastapi import APIRouter, HTTPException
from sqlmodel import col, select

from app import repair_ai
from app.api.deps import CurrentUser, RoleDep, SessionDep, require_role
from app.core.config import settings
from app.dorm_data import residence_location
from app.models import User
from app.repair_models import (
    AssignRepair,
    AssistRequest,
    AssistResponse,
    RepairCreate,
    RepairDetail,
    RepairEvent,
    RepairEventView,
    RepairList,
    RepairProfile,
    RepairRole,
    RepairStatus,
    RepairTicket,
    RepairView,
    RepairWorker,
    UpdateRepairStatus,
    UserRepairRole,
)

router = APIRouter(prefix="/repairs", tags=["repairs"])


def get_ticket(
    session: SessionDep,
    ticket_id: uuid.UUID,
    user: User,
    role: RepairRole,
    *,
    lock: bool = False,
) -> RepairTicket:
    query = select(RepairTicket).where(RepairTicket.id == ticket_id)
    if role == RepairRole.STUDENT:
        query = query.where(RepairTicket.student_id == user.id)
    if role == RepairRole.WORKER:
        query = query.where(RepairTicket.worker_id == user.id)
    if lock:
        query = query.with_for_update()
    ticket = session.exec(query).one_or_none()
    if ticket is None:
        raise HTTPException(status_code=404, detail="未找到工单。")
    return ticket


def save_status(
    session: SessionDep, ticket: RepairTicket, actor: User, status: RepairStatus
) -> RepairView:
    ticket.status = status
    session.add(ticket)
    session.flush()
    session.add(RepairEvent(ticket_id=ticket.id, actor_id=actor.id, status=status))
    session.commit()
    return RepairView.model_validate(ticket, from_attributes=True)


@router.get("/profile")
def read_repair_profile(user: CurrentUser, role: RoleDep) -> RepairProfile:
    return RepairProfile(
        name=user.full_name or user.email,
        role=role,
        assistant_mode=settings.REPAIR_ASSISTANT_MODE,
    )


@router.get("/workers")
def read_workers(session: SessionDep, role: RoleDep) -> list[RepairWorker]:
    require_role(role, RepairRole.ADMIN)
    workers = session.exec(
        select(User)
        .join(UserRepairRole, col(User.id) == col(UserRepairRole.user_id))
        .where(UserRepairRole.role == RepairRole.WORKER, User.is_active)
        .order_by(col(User.full_name), col(User.id))
    )
    return [
        RepairWorker(id=worker.id, name=worker.full_name or worker.email)
        for worker in workers
    ]


@router.post("/assist")
def assist_repair(
    payload: AssistRequest, session: SessionDep, user: CurrentUser, role: RoleDep
) -> AssistResponse:
    require_role(role, RepairRole.STUDENT)
    try:
        return repair_ai.assist(
            session, payload.text, default_location=residence_location(session, user)
        )
    except repair_ai.ModelUnavailable:
        raise HTTPException(
            status_code=503, detail="智能助手暂不可用，你可以直接填写报修表单。"
        )


@router.get("/")
def list_repairs(session: SessionDep, user: CurrentUser, role: RoleDep) -> RepairList:
    query = select(RepairTicket)
    if role == RepairRole.STUDENT:
        query = query.where(RepairTicket.student_id == user.id)
    if role == RepairRole.WORKER:
        query = query.where(RepairTicket.worker_id == user.id)
    tickets = session.exec(
        query.order_by(col(RepairTicket.created_at).desc(), col(RepairTicket.id))
    )
    return RepairList(
        tickets=[
            RepairView.model_validate(ticket, from_attributes=True)
            for ticket in tickets
        ]
    )


@router.post("/", status_code=201)
def create_repair(
    payload: RepairCreate, session: SessionDep, user: CurrentUser, role: RoleDep
) -> RepairView:
    require_role(role, RepairRole.STUDENT)
    ticket = RepairTicket(student_id=user.id, **payload.model_dump())
    return save_status(session, ticket, user, RepairStatus.PENDING)


@router.get("/{ticket_id}")
def read_repair(
    ticket_id: uuid.UUID, session: SessionDep, user: CurrentUser, role: RoleDep
) -> RepairDetail:
    ticket = get_ticket(session, ticket_id, user, role)
    worker = session.get(User, ticket.worker_id) if ticket.worker_id else None
    history = session.exec(
        select(RepairEvent, User)
        .join(User, col(RepairEvent.actor_id) == col(User.id))
        .where(RepairEvent.ticket_id == ticket.id)
        .order_by(col(RepairEvent.id))
    )
    return RepairDetail(
        **RepairView.model_validate(ticket, from_attributes=True).model_dump(),
        worker_name=(worker.full_name or worker.email) if worker else None,
        events=[
            RepairEventView(
                status=RepairStatus(event.status),
                actor=actor.full_name or actor.email,
                created_at=event.created_at,
            )
            for event, actor in history
        ],
    )


@router.post("/{ticket_id}/assign")
def assign_repair(
    ticket_id: uuid.UUID,
    payload: AssignRepair,
    session: SessionDep,
    user: CurrentUser,
    role: RoleDep,
) -> RepairView:
    require_role(role, RepairRole.ADMIN)
    ticket = get_ticket(session, ticket_id, user, role, lock=True)
    if ticket.status != RepairStatus.PENDING:
        raise HTTPException(status_code=409, detail="只有待派单的工单可以派单。")
    worker = session.get(User, payload.worker_id)
    worker_role = session.get(UserRepairRole, payload.worker_id)
    if (
        not worker
        or not worker.is_active
        or not worker_role
        or worker_role.role != RepairRole.WORKER
    ):
        raise HTTPException(status_code=422, detail="请选择有效的维修人员。")
    ticket.worker_id = worker.id
    return save_status(session, ticket, user, RepairStatus.ASSIGNED)


NEXT_STATUS = {
    RepairStatus.ASSIGNED: RepairStatus.WORKING,
    RepairStatus.WORKING: RepairStatus.COMPLETED,
}


@router.post("/{ticket_id}/status")
def update_repair_status(
    ticket_id: uuid.UUID,
    payload: UpdateRepairStatus,
    session: SessionDep,
    user: CurrentUser,
    role: RoleDep,
) -> RepairView:
    require_role(role, RepairRole.WORKER)
    ticket = get_ticket(session, ticket_id, user, role, lock=True)
    if NEXT_STATUS.get(RepairStatus(ticket.status)) != payload.status:
        raise HTTPException(status_code=409, detail="工单当前状态不允许此操作。")
    return save_status(session, ticket, user, payload.status)
