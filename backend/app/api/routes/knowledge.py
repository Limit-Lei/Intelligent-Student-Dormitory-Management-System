from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlmodel import select

from app.api.deps import SessionDep
from app.api.routes.dorms import AdminDep
from app.knowledge_models import (
    KnowledgeDocument,
    KnowledgeDraft,
    KnowledgeEdit,
    KnowledgeRevision,
    RetrievalHit,
    RetrievalInput,
)
from app.knowledge_service import publish_document, remove_chunks, sections
from app.repair_ai import (
    MIN_SIMILARITY,
    MIN_TOP_SIMILARITY,
    ModelUnavailable,
    grounded_contexts,
    retrieve,
)
from app.repair_models import utc_now

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def editable(session: SessionDep, document_id: str, revision: int) -> KnowledgeDocument:
    doc = session.get(KnowledgeDocument, document_id, with_for_update=True)
    if doc is None:
        raise HTTPException(404, "文档不存在。")
    if doc.job_id:
        raise HTTPException(409, "文档正在发布，请等待任务完成。")
    if doc.revision != revision:
        raise HTTPException(409, "草稿已被其他管理员更新，请查看最新稿后合并。")
    return doc


def update_draft(doc: KnowledgeDocument, draft: KnowledgeDraft) -> None:
    if not draft.title.strip():
        raise HTTPException(422, "请填写标题。")
    doc.title = draft.title.strip()
    doc.topic = draft.topic
    doc.markdown = draft.markdown
    doc.updated_at = utc_now()
    doc.error = None


@router.get("/")
def list_documents(session: SessionDep, _admin: AdminDep) -> list[KnowledgeDocument]:
    return list(session.exec(select(KnowledgeDocument).order_by(KnowledgeDocument.id)))


@router.post("/", status_code=201)
def create_document(
    draft: KnowledgeDraft, session: SessionDep, _admin: AdminDep
) -> KnowledgeDocument:
    doc = KnowledgeDocument(
        id=str(uuid4()), title=draft.title, topic=draft.topic, markdown=draft.markdown
    )
    update_draft(doc, draft)
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


@router.put("/{document_id:path}")
def save_document(
    document_id: str, draft: KnowledgeEdit, session: SessionDep, _admin: AdminDep
) -> KnowledgeDocument:
    doc = editable(session, document_id, draft.revision)
    update_draft(doc, draft)
    doc.revision += 1
    session.commit()
    session.refresh(doc)
    return doc


@router.post("/publish/{document_id:path}", status_code=202)
def queue_publish(
    document_id: str,
    body: KnowledgeRevision,
    background: BackgroundTasks,
    session: SessionDep,
    _admin: AdminDep,
) -> KnowledgeDocument:
    doc = editable(session, document_id, body.revision)
    try:
        sections(doc.markdown)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    job = uuid4()
    doc.job_id = job
    doc.error = None
    session.commit()
    session.refresh(doc)
    background.add_task(publish_document, doc.id, job)
    return doc


@router.post("/take-down/{document_id:path}")
def take_down(
    document_id: str, body: KnowledgeRevision, session: SessionDep, _admin: AdminDep
) -> KnowledgeDocument:
    doc = editable(session, document_id, body.revision)
    remove_chunks(session, doc.id)
    doc.active = False
    session.commit()
    session.refresh(doc)
    return doc


@router.post("/retrieve")
def test_retrieval(
    body: RetrievalInput, session: SessionDep, _admin: AdminDep
) -> list[RetrievalHit]:
    if not body.question.strip():
        raise HTTPException(422, "请输入测试问题。")
    try:
        ranked = retrieve(session, body.question, body.topic)
    except ModelUnavailable as exc:
        raise HTTPException(503, "暂时无法生成检索向量，请检查 Ollama。") from exc
    included = {doc.id for doc in grounded_contexts(ranked)}
    top_passes = bool(ranked and ranked[0][1] >= MIN_TOP_SIMILARITY)
    return [
        RetrievalHit(
            id=doc.metadata["chunk_id"],
            title=doc.metadata["title"],
            section=doc.metadata["section"],
            text=doc.page_content,
            similarity=score,
            included=doc.id in included,
            filtered_reason=(
                f"最高相似度低于 {MIN_TOP_SIMILARITY}"
                if not top_passes
                else f"相似度低于 {MIN_SIMILARITY}"
                if doc.id not in included
                else None
            ),
        )
        for doc, score in ranked
    ]
