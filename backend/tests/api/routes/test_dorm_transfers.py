from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email

DORMS = "/api/v1/dorms"
TRANSFERS = "/api/v1/dorm-transfers"


@pytest.fixture
def dorm_setup(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
):
    admin = superuser_token_headers
    students = [
        authentication_token_from_email(client=client, email=random_email(), db=db)
        for _ in range(2)
    ]
    building = client.post(
        f"{DORMS}/buildings",
        headers=admin,
        json={"name": f"调宿测试楼 {uuid4().hex[:6]}"},
    ).json()
    room = client.post(
        f"{DORMS}/rooms",
        headers=admin,
        json={"building_id": building["id"], "number": "501"},
    ).json()
    beds = [
        client.post(
            f"{DORMS}/beds",
            headers=admin,
            json={"room_id": room["id"], "number": str(number)},
        ).json()["id"]
        for number in range(1, 5)
    ]
    stays = []
    for headers, bed in zip(students, beds, strict=False):
        student_id = client.get("/api/v1/users/me", headers=headers).json()["id"]
        response = client.post(
            f"{DORMS}/stays",
            headers=admin,
            json={"student_id": student_id, "bed_id": bed},
        )
        assert response.status_code == 201
        stays.append(response.json()["id"])
    return admin, students, beds, stays


def apply(client: TestClient, student: dict[str, str], bed_id: str):
    return client.post(
        f"{TRANSFERS}/",
        headers=student,
        json={"target_bed_id": bed_id, "reason": "希望调整住宿安排"},
    )


def test_concurrent_approval_moves_only_one_student_and_keeps_other_original_bed(
    client: TestClient, dorm_setup
):
    admin, students, beds, stays = dorm_setup
    applications = [apply(client, student, beds[2]) for student in students]
    assert [response.status_code for response in applications] == [201, 201]
    ids = [response.json()["id"] for response in applications]

    def approve(transfer_id: str):
        return client.post(f"{TRANSFERS}/{transfer_id}/approve", headers=admin)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(approve, ids))
    assert sorted(response.status_code for response in results) == [200, 409]

    winner = next(
        index for index, response in enumerate(results) if response.status_code == 200
    )
    loser = 1 - winner
    current = [
        client.get(f"{DORMS}/me", headers=student).json()["stay"]
        for student in students
    ]
    assert current[winner]["bed_id"] == beds[2]
    assert current[winner]["id"] == results[winner].json()["new_stay_id"]
    assert current[loser]["bed_id"] == beds[loser]
    own = client.get(f"{TRANSFERS}/mine", headers=students[loser]).json()
    assert [(transfer["id"], transfer["status"]) for transfer in own] == [
        (ids[loser], "pending")
    ]
    history = client.get(f"{DORMS}/stays", headers=admin).json()
    assert any(item["id"] == stays[winner] and item["ended_at"] for item in history)
    choices = client.get(f"{TRANSFERS}/available", headers=students[loser]).json()
    assert beds[winner] in {bed["bed_id"] for bed in choices}
    assert beds[2] not in {bed["bed_id"] for bed in choices}

    assert (
        client.post(
            f"{TRANSFERS}/{ids[loser]}/withdraw", headers=students[winner]
        ).status_code
        == 404
    )
    withdrawn = client.post(
        f"{TRANSFERS}/{ids[loser]}/withdraw", headers=students[loser]
    ).json()
    assert withdrawn["status"] == "withdrawn"
    assert apply(client, students[loser], beds[3]).status_code == 201


def test_checkout_invalidates_only_pending_application_and_never_moves_student(
    client: TestClient, dorm_setup
):
    admin, students, beds, stays = dorm_setup
    response = apply(client, students[0], beds[3])
    assert response.status_code == 201
    transfer_id = response.json()["id"]

    assert (
        client.post(f"{DORMS}/stays/{stays[0]}/end", headers=admin).status_code == 200
    )
    assert client.get(f"{DORMS}/me", headers=students[0]).json() == {"stay": None}
    application = client.get(f"{TRANSFERS}/mine", headers=students[0]).json()[0]
    assert application["status"] == "invalidated"
    assert application["resolved_at"]
    assert application["note"] == "原入住已结束，调宿申请失效。"
    assert (
        client.post(f"{TRANSFERS}/{transfer_id}/approve", headers=admin).status_code
        == 409
    )
    assert apply(client, students[0], beds[2]).status_code == 409


def test_submission_and_review_enforce_current_bed_pending_status_and_rejection_note(
    client: TestClient, dorm_setup
):
    admin, students, beds, _ = dorm_setup
    assert apply(client, students[0], beds[0]).status_code == 409
    transfer_id = apply(client, students[0], beds[2]).json()["id"]
    assert apply(client, students[0], beds[3]).status_code == 409
    reject_path = f"{TRANSFERS}/{transfer_id}/reject"
    assert (
        client.post(reject_path, headers=students[0], json={"note": "理由"}).status_code
        == 403
    )
    assert (
        client.post(reject_path, headers=admin, json={"note": "  "}).status_code == 422
    )

    assert (
        client.patch(
            f"{DORMS}/beds/{beds[2]}", headers=admin, json={"active": False}
        ).status_code
        == 200
    )
    assert (
        client.post(f"{TRANSFERS}/{transfer_id}/approve", headers=admin).status_code
        == 409
    )
    response = client.post(reject_path, headers=admin, json={"note": "该床位停用检修"})
    assert response.status_code == 200 and response.json()["status"] == "rejected"
    assert response.json()["note"] == "该床位停用检修"
    assert (
        client.get(f"{DORMS}/me", headers=students[0]).json()["stay"]["bed_id"]
        == beds[0]
    )
