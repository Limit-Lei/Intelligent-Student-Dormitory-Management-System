from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import knowledge_service, repair_ai
from app.core.db import engine
from app.knowledge_models import KnowledgeDocument
from app.repair_models import KnowledgeChunk

BASE = "/api/v1/knowledge"
VECTOR = [1.0] + [0.0] * 1023


def test_publication_keeps_previous_index_until_success_and_supports_take_down(
    client: TestClient, superuser_token_headers, normal_user_token_headers, monkeypatch
):
    admin = superuser_token_headers
    assert client.get(f"{BASE}/", headers=normal_user_token_headers).status_code == 403
    assert any(
        item["id"] == "policy/transfer" and item["active"]
        for item in client.get(f"{BASE}/", headers=admin).json()
    )
    draft = {
        "title": "Transfer policy test",
        "topic": "policy",
        "markdown": "## Rule\nold public rule",
    }
    created = client.post(f"{BASE}/", headers=admin, json=draft)
    assert created.status_code == 201
    doc = created.json()
    doc_id = doc["id"]
    publish = f"{BASE}/publish/{doc_id}"
    take_down = f"{BASE}/take-down/{doc_id}"
    edit = f"{BASE}/{doc_id}"
    enter_worker = Event()
    release_worker = Event()

    def embed_delayed(values):
        enter_worker.set()
        if not release_worker.wait(10):
            raise RuntimeError("Test publication did not release the worker")
        return [VECTOR for _ in values]

    def embed_fails(_values):
        raise repair_ai.ModelUnavailable("Test Ollama failure")

    def matches():
        response = client.post(
            f"{BASE}/retrieve",
            headers=admin,
            json={"topic": "policy", "question": "transfer rule"},
        )
        assert response.status_code == 200
        return [hit for hit in response.json() if hit["id"] == f"{doc_id}#1"]

    def current():
        return next(
            item
            for item in client.get(f"{BASE}/", headers=admin).json()
            if item["id"] == doc_id
        )

    monkeypatch.setattr(repair_ai, "embed", lambda values: [VECTOR for _ in values])
    monkeypatch.setattr(
        knowledge_service, "embed", lambda values: [VECTOR for _ in values]
    )
    try:
        assert (
            client.post(publish, headers=admin, json={"revision": 1}).status_code == 202
        )
        assert matches()[0]["text"] == "old public rule"

        draft["markdown"] = "## Rule\nnew public rule"
        assert (
            client.put(edit, headers=admin, json={**draft, "revision": 1}).json()[
                "revision"
            ]
            == 2
        )
        assert (
            client.put(edit, headers=admin, json={**draft, "revision": 1}).status_code
            == 409
        )
        assert matches()[0]["text"] == "old public rule"

        monkeypatch.setattr(knowledge_service, "embed", embed_fails)
        assert (
            client.post(publish, headers=admin, json={"revision": 2}).status_code == 202
        )
        assert current()["error"] and current()["markdown"] == draft["markdown"]
        assert matches()[0]["text"] == "old public rule"

        with Session(engine) as session:
            item = session.get_one(KnowledgeDocument, doc_id)
            item.job_id = uuid4()
            session.commit()
        knowledge_service.recover_jobs()
        assert current()["error"] == knowledge_service.INTERRUPTED
        assert matches()[0]["text"] == "old public rule"

        monkeypatch.setattr(knowledge_service, "embed", embed_delayed)
        with ThreadPoolExecutor(max_workers=1) as executor:
            pending = executor.submit(
                client.post, publish, headers=admin, json={"revision": 2}
            )
            try:
                assert enter_worker.wait(10)
                assert current()["job_id"]
                assert matches()[0]["text"] == "old public rule"
                assert (
                    client.put(
                        edit, headers=admin, json={**draft, "revision": 2}
                    ).status_code
                    == 409
                )
                assert (
                    client.post(
                        publish, headers=admin, json={"revision": 2}
                    ).status_code
                    == 409
                )
                assert (
                    client.post(
                        take_down, headers=admin, json={"revision": 2}
                    ).status_code
                    == 409
                )
                knowledge_service.recover_jobs()
                assert current()["job_id"]
            finally:
                release_worker.set()
            assert pending.result(timeout=10).status_code == 202
        assert current()["published_markdown"] == draft["markdown"]
        assert matches()[0]["text"] == "new public rule"
        assert matches()[0]["included"]
        assert (
            client.post(take_down, headers=admin, json={"revision": 2}).status_code
            == 200
        )
        assert not current()["active"]
        assert current()["published_markdown"] == draft["markdown"]
        assert matches() == []
    finally:
        with Session(engine) as session:
            chunk = session.get(KnowledgeChunk, f"{doc_id}#1")
            if chunk:
                session.delete(chunk)
            session.delete(session.get_one(KnowledgeDocument, doc_id))
            session.commit()
