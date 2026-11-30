import uuid
from uuid import NAMESPACE_URL, uuid5

from sqlmodel import Session, col, select

from app.dorm_models import DormBed, DormBuilding, DormRoom, DormStay, StayView
from app.models import User


def current_stay(
    session: Session, student_id: uuid.UUID, *, lock: bool = False
) -> DormStay | None:
    query = select(DormStay).where(
        DormStay.student_id == student_id, col(DormStay.ended_at).is_(None)
    )
    return session.exec(query.with_for_update() if lock else query).one_or_none()


def bed_labels(session: Session, bed_id: uuid.UUID) -> tuple[str, str, str]:
    building, room, bed = session.exec(
        select(DormBuilding.name, DormRoom.number, DormBed.number)
        .select_from(DormBed)
        .join(DormRoom, col(DormRoom.id) == col(DormBed.room_id))
        .join(DormBuilding, col(DormBuilding.id) == col(DormRoom.building_id))
        .where(DormBed.id == bed_id)
    ).one()
    return building, room, bed


def stay_view(
    stay: DormStay, student: User, *, session: Session | None = None
) -> StayView:
    building_name, room_number, bed_number = (
        stay.building_name,
        stay.room_number,
        stay.bed_number,
    )
    if session is not None and stay.ended_at is None:
        building_name, room_number, bed_number = bed_labels(session, stay.bed_id)
    return StayView(
        id=stay.id,
        student_id=stay.student_id,
        bed_id=stay.bed_id,
        student_name=student.full_name or student.email,
        building_name=building_name,
        room_number=room_number,
        bed_number=bed_number,
        location=f"{building_name}{room_number}",
        started_at=stay.started_at,
        ended_at=stay.ended_at,
    )


def residence_location(session: Session, student: User) -> str | None:
    stay = current_stay(session, student.id)
    return stay_view(stay, student, session=session).location if stay else None


def seed_catalog(session: Session) -> None:
    for name, numbers in (("2号楼", ("406", "407")), ("3号楼", ("502", "503"))):
        building_id = uuid5(NAMESPACE_URL, f"dorm-catalog:{name}")
        building = (
            session.get(DormBuilding, building_id)
            or session.exec(
                select(DormBuilding).where(DormBuilding.name == name)
            ).first()
        )
        if building is None:
            building = DormBuilding(id=building_id, name=name)
            session.add(building)
            session.flush()
        for number in numbers:
            room_id = uuid5(building.id, number)
            room = (
                session.get(DormRoom, room_id)
                or session.exec(
                    select(DormRoom).where(
                        DormRoom.building_id == building.id, DormRoom.number == number
                    )
                ).first()
            )
            if room is None:
                room = DormRoom(id=room_id, building_id=building.id, number=number)
                session.add(room)
                session.flush()
            for bed_number in ("1", "2", "3", "4"):
                bed_id = uuid5(room.id, bed_number)
                if (
                    session.get(DormBed, bed_id)
                    or session.exec(
                        select(DormBed).where(
                            DormBed.room_id == room.id, DormBed.number == bed_number
                        )
                    ).first()
                ):
                    continue
                session.add(DormBed(id=bed_id, room_id=room.id, number=bed_number))
