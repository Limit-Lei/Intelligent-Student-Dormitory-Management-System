from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlmodel import Session, delete

from app.core.config import settings
from app.core.db import engine, init_db
from app.dorm_models import DormBed, DormBuilding, DormRoom, DormStay
from app.main import app
from app.models import Item, User
from app.repair_models import RepairEvent, RepairTicket
from app.transfer_models import DormTransfer
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import get_superuser_token_headers


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session]:
    if make_url(str(settings.DATABASE_URL)).database == "dorm_repair":
        pytest.exit("Use the separate dorm_repair_test database to run tests.")
    with Session(engine) as session:
        init_db(session)
        yield session
        session.exec(delete(DormTransfer))
        session.exec(delete(DormStay))
        session.exec(delete(DormBed))
        session.exec(delete(DormRoom))
        session.exec(delete(DormBuilding))
        session.exec(delete(RepairEvent))
        session.exec(delete(RepairTicket))
        statement = delete(Item)
        session.execute(statement)
        statement = delete(User)
        session.execute(statement)
        session.commit()


@pytest.fixture(scope="module")
def client() -> Generator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture(scope="module")
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_email(
        client=client, email=settings.EMAIL_TEST_USER, db=db
    )
