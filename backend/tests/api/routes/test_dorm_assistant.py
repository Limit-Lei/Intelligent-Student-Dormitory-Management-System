from fastapi.testclient import TestClient

from app.core.config import settings
from tests.api.routes.test_dorms import DORMS

ASSISTANT = "/api/v1/dorm-assistant"


def test_transfer_policy_and_personal_navigation(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "REPAIR_ASSISTANT_MODE", "demo")
    response = client.post(
        ASSISTANT,
        headers=normal_user_token_headers,
        json={"text": "调宿期间原床还在吗"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] == "policy"
    assert payload["policy"]["citations"][0]["id"] == "policy/transfer#1"

    own_transfer = client.post(
        ASSISTANT, headers=normal_user_token_headers, json={"text": "我的调宿通过了吗"}
    )
    assert own_transfer.json()["navigate_to"] == "transfers"


def test_assistant_handles_both_needs_and_guides_personal_queries(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    superuser_token_headers: dict[str, str],
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "REPAIR_ASSISTANT_MODE", "demo")
    student = normal_user_token_headers
    administrator = superuser_token_headers
    student_id = client.get("/api/v1/users/me", headers=student).json()["id"]
    building = client.post(
        f"{DORMS}/buildings", headers=administrator, json={"name": "星河楼"}
    ).json()
    room = client.post(
        f"{DORMS}/rooms",
        headers=administrator,
        json={"building_id": building["id"], "number": "201"},
    ).json()
    bed = client.post(
        f"{DORMS}/beds",
        headers=administrator,
        json={"room_id": room["id"], "number": "1"},
    ).json()
    assert (
        client.post(
            f"{DORMS}/stays",
            headers=administrator,
            json={"student_id": student_id, "bed_id": bed["id"]},
        ).status_code
        == 201
    )

    message = "帮我报修洗手池漏水，顺便问一下退宿要带什么材料"
    response = client.post(ASSISTANT, headers=student, json={"text": message})
    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] == "both"
    assert payload["repair"]["draft"]["location"] == "星河楼201"
    assert payload["repair"]["draft"]["category"] == "plumbing"
    assert payload["repair"]["citations"][0]["id"] == "sink#1"
    assert payload["policy"]["citations"][0]["id"] == "policy/move-out#1"
    assert client.get("/api/v1/repairs/", headers=student).json()["tickets"] == []

    own_room = client.post(ASSISTANT, headers=student, json={"text": "我住哪间"})
    assert own_room.json()["navigate_to"] == "housing"
    own_ticket = client.post(
        ASSISTANT, headers=student, json={"text": "我的报修修好了吗"}
    )
    assert own_ticket.json()["navigate_to"] == "tickets"
    unclear = client.post(
        ASSISTANT, headers=student, json={"text": "宿舍的事帮我看一下"}
    )
    assert unclear.json()["intent"] == "clarify"
    assert unclear.json()["clarification"]
    assert (
        client.post(
            ASSISTANT, headers=administrator, json={"text": message}
        ).status_code
        == 403
    )
