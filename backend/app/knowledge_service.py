import logging
import re
from uuid import UUID

from sqlalchemy import text
from sqlmodel import Session, col, select

from app.core.db import engine
from app.knowledge_models import KnowledgeDocument
from app.repair_ai import ModelUnavailable, embed
from app.repair_models import KnowledgeChunk, utc_now

logger = logging.getLogger(__name__)
HEADING = re.compile(r"^ {0,3}##[ \t]+(.+?)\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
INTERRUPTED = "发布因服务重启而中断，请重试。"


def sections(markdown: str) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    heading: str | None = None
    lines: list[str] = []
    fence = ""
    for line in markdown.splitlines():
        marker = FENCE.match(line)
        if marker:
            token = marker[1]
            if not fence:
                fence = token
            elif token.startswith(fence) and not line[marker.end() :].strip():
                fence = ""
            lines.append(line)
            continue
        match = HEADING.fullmatch(line) if not fence else None
        if match:
            if heading is not None:
                result.append((heading, "\n".join(lines).strip()))
            heading = match[1].strip()
            lines = []
        else:
            lines.append(line)
    if heading is not None:
        result.append((heading, "\n".join(lines).strip()))
    if not result or any(not heading or not body for heading, body in result):
        raise ValueError("请添加 Markdown 二级标题，并为每个章节填写正文。")
    return result


def build_chunks(
    document_id: str, title: str, topic: str, parts: list[tuple[str, str]]
) -> list[KnowledgeChunk]:
    vectors = []
    for start in range(0, len(parts), 8):
        vectors.extend(
            embed(
                [
                    f"{title}\n{heading}\n{body}"
                    for heading, body in parts[start : start + 8]
                ]
            )
        )
    return [
        KnowledgeChunk(
            id=f"{document_id}#{index}",
            title=title,
            topic=topic,
            section=heading,
            text=body,
            embedding=vector,
        )
        for index, ((heading, body), vector) in enumerate(
            zip(parts, vectors, strict=True), start=1
        )
    ]


def remove_chunks(session: Session, document_id: str) -> None:
    session.connection().execute(
        text("DELETE FROM repair_knowledge_chunk WHERE split_part(id, '#', 1) = :id"),
        {"id": document_id},
    )


def claim_job(session: Session, job: UUID) -> bool:
    return bool(
        session.connection()
        .execute(
            text("SELECT pg_try_advisory_xact_lock(hashtextextended(:job, 0))"),
            {"job": str(job)},
        )
        .scalar_one()
    )


def recover_jobs() -> None:
    with Session(engine) as session:
        jobs = session.exec(
            select(KnowledgeDocument).where(col(KnowledgeDocument.job_id).is_not(None))
        ).all()
        for doc in jobs:
            job = doc.job_id
            if job is not None and claim_job(session, job):
                session.refresh(doc, with_for_update=True)
                if doc.job_id == job:
                    doc.job_id = None
                    doc.error = INTERRUPTED
        session.commit()


def publish_document(document_id: str, job: UUID) -> None:
    with Session(engine) as session:
        if not claim_job(session, job):
            return
        doc = session.get(KnowledgeDocument, document_id)
        if doc is None or doc.job_id != job:
            return

        # Keep the old published rows available while Ollama generates embeddings.
        try:
            chunks = build_chunks(
                document_id, doc.title, doc.topic, sections(doc.markdown)
            )
            session.refresh(doc, with_for_update=True)
            with session.begin_nested():
                remove_chunks(session, document_id)
                session.add_all(chunks)
                doc.published_title = doc.title
                doc.published_topic = doc.topic
                doc.published_markdown = doc.markdown
                doc.published_at = utc_now()
                doc.active = True
                doc.job_id = None
                session.flush()
        except ModelUnavailable:
            logger.exception("Ollama embedding failed for %s", document_id)
            doc.error = "Ollama 向量生成失败，请检查服务和模型后重试。"
            doc.job_id = None
        except Exception:
            logger.exception("Knowledge publishing failed for %s", document_id)
            doc.error = "资料索引写入失败，请重试。"
            doc.job_id = None
        session.commit()


def demo_citation(session: Session, chunk_id: str):
    from app.repair_models import Citation

    document_id, _, number = chunk_id.partition("#")
    doc = session.get(KnowledgeDocument, document_id)
    if (
        doc is None
        or not doc.active
        or not doc.published_markdown
        or not doc.published_title
    ):
        return None
    parts = sections(doc.published_markdown)
    index = int(number) - 1
    if index >= len(parts):
        return None
    heading, body = parts[index]
    return Citation(
        id=chunk_id, title=doc.published_title, section=heading, excerpt=body
    )
