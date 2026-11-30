from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlmodel import Session

from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email

DORMS = "/api/v1/dorms"


def test_administrator_assigns_and_releases_a_bed(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    admin = superuser_token_headers
    students = [
        authentication_token_from_email(client=client, email=random_email(), db=db)
        for _ in range(2)
    ]
    student_ids = [
        client.get("/api/v1/users/me", headers=headers).json()["id"]
        for headers in students
    ]
    assert client.get(f"{DORMS}/me", headers=students[0]).json() == {"stay": None}
    assert (
        client.post(
            f"{DORMS}/buildings", headers=students[0], json={"name": "学生不可创建"}
        ).status_code
        == 403
    )

    building = client.post(f"{DORMS}/buildings", headers=admin, json={"name": "学苑楼"})
    assert building.status_code == 201
    room = client.post(
        f"{DORMS}/rooms",
        headers=admin,
        json={"building_id": building.json()["id"], "number": "305"},
    )
    assert room.status_code == 201
    bed = client.post(
        f"{DORMS}/beds",
        headers=admin,
        json={"room_id": room.json()["id"], "number": "1"},
    )
    assert bed.status_code == 201
    bed_id = bed.json()["id"]

    def assign(student_id: str):
        return client.post(
            f"{DORMS}/stays",
            headers=admin,
            json={"student_id": student_id, "bed_id": bed_id},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(assign, student_ids))
    assert sorted(response.status_code for response in results) == [201, 409]

    winner = next(
        index for index, response in enumerate(results) if response.status_code == 201
    )
    stay_id = results[winner].json()["id"]
    current = client.get(f"{DORMS}/me", headers=students[winner]).json()["stay"]
    assert current["location"] == "学苑楼305"
    assert current["bed_number"] == "1"
    assert client.get(f"{DORMS}/me", headers=students[1 - winner]).json() == {
        "stay": None
    }

    second_bed = client.post(
        f"{DORMS}/beds",
        headers=admin,
        json={"room_id": room.json()["id"], "number": "2"},
    ).json()["id"]
    assert (
        client.post(
            f"{DORMS}/stays",
            headers=admin,
            json={"student_id": student_ids[winner], "bed_id": second_bed},
        ).status_code
        == 409
    )

    bed_path = f"{DORMS}/beds/{bed_id}"
    assert (
        client.patch(bed_path, headers=admin, json={"active": False}).status_code == 409
    )
    assert client.post(f"{DORMS}/stays/{stay_id}/end", headers=admin).status_code == 200
    assert client.get(f"{DORMS}/me", headers=students[winner]).json() == {"stay": None}
    assert (
        client.patch(bed_path, headers=admin, json={"active": False}).json()["active"]
        is False
    )
    assert assign(student_ids[1 - winner]).status_code == 409
    assert (
        client.patch(bed_path, headers=admin, json={"active": True}).status_code == 200
    )
    assert assign(student_ids[1 - winner]).status_code == 201
    history = client.get(f"{DORMS}/stays", headers=admin).json()
    assert any(
        record["id"] == stay_id and record["ended_at"] is not None for record in history
    )
