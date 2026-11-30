import argparse
import logging
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from sqlmodel import Session, delete, select

from app import crud
from app.core.db import engine, init_db
from app.dorm_data import seed_catalog
from app.knowledge_models import KnowledgeDocument
from app.models import User, UserCreate
from app.repair_models import (
    KnowledgeChunk,
    RepairCategory,
    RepairEvent,
    RepairRole,
    RepairStatus,
    RepairTicket,
    UserRepairRole,
    utc_now,
)

DEMO_PASSWORD = "DormDemo2026!"


def index_knowledge() -> int:
    from app.knowledge_service import build_chunks, sections

    with Session(engine) as session:
        docs = session.exec(
            select(KnowledgeDocument).order_by(KnowledgeDocument.id).with_for_update()
        ).all()
        chunks = []
        for doc in docs:
            if (
                doc.active
                and doc.published_title
                and doc.published_topic
                and doc.published_markdown
            ):
                chunks.extend(
                    build_chunks(
                        doc.id,
                        doc.published_title,
                        doc.published_topic,
                        sections(doc.published_markdown),
                    )
                )
        session.exec(delete(KnowledgeChunk))
        session.add_all(chunks)
        session.commit()
    return len(chunks)


def get_demo_user(session: Session, email: str, name: str, role: RepairRole) -> User:
    user = crud.get_user_by_email(session=session, email=email)
    if user is None:
        user = crud.create_user(
            session=session,
            user_create=UserCreate(email=email, full_name=name, password=DEMO_PASSWORD),
        )
    assigned = session.get(UserRepairRole, user.id)
    if assigned is None:
        session.add(UserRepairRole(user_id=user.id, role=role))
        session.flush()
    elif assigned.role != role:
        raise ValueError(f"The demo account {email} already has a different role")
    return user


def seed_demo() -> None:
    with Session(engine) as session:
        init_db(session)
        student = get_demo_user(
            session, "student@demo.example.com", "林同学", RepairRole.STUDENT
        )
        admin = get_demo_user(
            session, "admin@demo.example.com", "值班管理员", RepairRole.ADMIN
        )
        worker = get_demo_user(
            session, "worker@demo.example.com", "王师傅", RepairRole.WORKER
        )
        seed_catalog(session)
        examples = [
            (
                "2号楼 406",
                RepairCategory.ELECTRICAL,
                "宿舍顶灯闪烁",
                RepairStatus.PENDING,
            ),
            (
                "3号楼 502",
                RepairCategory.ACCESS,
                "阳台窗户关合困难",
                RepairStatus.WORKING,
            ),
            (
                "3号楼 502",
                RepairCategory.FURNITURE,
                "书桌侧板松动",
                RepairStatus.COMPLETED,
            ),
        ]
        for offset, (location, category, description, status) in enumerate(examples):
            ticket_id = uuid5(NAMESPACE_URL, f"dorm-repair-demo:{offset}")
            if session.get(RepairTicket, ticket_id):
                continue
            created_at = utc_now() - timedelta(days=offset + 1)
            assigned_worker = None if status == RepairStatus.PENDING else worker.id
            session.add(
                RepairTicket(
                    id=ticket_id,
                    student_id=student.id,
                    worker_id=assigned_worker,
                    category=category,
                    description=description,
                    location=location,
                    status=status,
                    created_at=created_at,
                )
            )
            session.flush()
            history = [
                (RepairStatus.PENDING, student),
                (RepairStatus.ASSIGNED, admin),
                (RepairStatus.WORKING, worker),
                (RepairStatus.COMPLETED, worker),
            ]
            for step, (event_status, actor) in enumerate(history):
                session.add(
                    RepairEvent(
                        ticket_id=ticket_id,
                        actor_id=actor.id,
                        status=event_status,
                        created_at=created_at + timedelta(minutes=step * 15),
                    )
                )
                if event_status == status:
                    break
        session.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare the local dorm repair demo")
    parser.add_argument("action", choices=["seed", "index"])
    command = parser.parse_args().action
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger = logging.getLogger(__name__)
    if command == "seed":
        seed_demo()
        logger.info("Demo accounts and repair tickets are ready")
    else:
        logger.info("Indexed %s knowledge passages", index_knowledge())


if __name__ == "__main__":
    main()
