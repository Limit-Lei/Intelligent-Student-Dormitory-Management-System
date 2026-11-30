import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.security import get_password_hash
from app.models import User
from tests.utils.utils import random_email


@pytest.fixture
def sign_in(client: TestClient, db: Session):
    from app.repair_models import RepairRole, UserRepairRole

    def create(role: RepairRole):
        user = User(
            email=random_email(), hashed_password=get_password_hash("repair-pass-123")
        )
        db.add(user)
        db.flush()
        db.add(UserRepairRole(user_id=user.id, role=role))
        db.commit()
        token = client.post(
            "/api/v1/login/access-token",
            data={"username": user.email, "password": "repair-pass-123"},
        ).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}, str(user.id)

    return create


def test_repair_lifecycle_and_access(client: TestClient, sign_in):
    from app.repair_models import RepairRole

    student, _ = sign_in(RepairRole.STUDENT)
    other_student, _ = sign_in(RepairRole.STUDENT)
    admin, _ = sign_in(RepairRole.ADMIN)
    worker, worker_id = sign_in(RepairRole.WORKER)
    other_worker, _ = sign_in(RepairRole.WORKER)

    created = client.post(
        "/api/v1/repairs/",
        headers=student,
        json={
            "location": "3号楼502",
            "category": "plumbing",
            "description": "洗手池下方漏水",
        },
    )
    assert created.status_code == 201
    path = f"/api/v1/repairs/{created.json()['id']}"
    assert client.get(path, headers=other_student).status_code == 404
    assert client.get(path, headers=worker).status_code == 404
    assert (
        client.post(
            f"{path}/assign", headers=student, json={"worker_id": worker_id}
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{path}/assign", headers=admin, json={"worker_id": worker_id}
        ).json()["status"]
        == "assigned"
    )
    assert (
        client.post(
            f"{path}/status", headers=other_worker, json={"status": "working"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"{path}/status", headers=worker, json={"status": "completed"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"{path}/status", headers=worker, json={"status": "working"}
        ).json()["status"]
        == "working"
    )
    assert (
        client.post(
            f"{path}/status", headers=worker, json={"status": "completed"}
        ).json()["status"]
        == "completed"
    )
    detail = client.get(path, headers=student).json()
    assert [event["status"] for event in detail["events"]] == [
        "pending",
        "assigned",
        "working",
        "completed",
    ]


def test_assistant_failure_preserves_manual_submission(
    client: TestClient, sign_in, monkeypatch
):
    from app import repair_ai
    from app.repair_models import RepairRole

    def unavailable(*_args, **_kwargs):
        raise repair_ai.ModelUnavailable("offline")

    monkeypatch.setattr(repair_ai, "assist", unavailable)
    student, _ = sign_in(RepairRole.STUDENT)
    response = client.post(
        "/api/v1/repairs/assist", headers=student, json={"text": "洗手池漏水"}
    )
    assert response.status_code == 503
    response = client.post(
        "/api/v1/repairs/",
        headers=student,
        json={
            "location": "3号楼502",
            "category": "plumbing",
            "description": "洗手池漏水",
        },
    )
    assert response.status_code == 201
