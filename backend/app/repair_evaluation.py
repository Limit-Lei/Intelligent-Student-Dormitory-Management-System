import argparse
import json
import logging
from pathlib import Path
from time import perf_counter

from pydantic import BaseModel
from sqlmodel import Session

from app.core.config import settings
from app.core.db import engine
from app.repair_ai import (
    MIN_SIMILARITY,
    MIN_TOP_SIMILARITY,
    TOP_K,
    ModelAnswer,
    answer_question,
    grounded_contexts,
    retrieve,
)

QUESTIONS = Path(__file__).resolve().parents[1] / "evaluation" / "questions.json"


class Case(BaseModel):
    id: str
    question: str
    source: str | None
    facts: list[list[str]]


class RetrievedChunk(BaseModel):
    id: str
    similarity: float


class CaseResult(Case):
    retrieved: list[RetrievedChunk]
    baseline: ModelAnswer
    baseline_seconds: float
    rag: ModelAnswer
    rag_seconds: float


class EvaluationReport(BaseModel):
    chat_model: str
    embedding_model: str
    minimum_cosine_similarity: float
    minimum_top_similarity: float
    top_k: int
    metrics: dict[str, tuple[int, int]]
    cases: list[CaseResult]


def matches_facts(case: Case, answer: str) -> bool:
    return all(
        any(word in answer for word in alternatives) for alternatives in case.facts
    )


def measure(cases: list[Case]) -> EvaluationReport:
    logger = logging.getLogger(__name__)
    rows = []
    for case in cases:
        started = perf_counter()
        baseline = answer_question(case.question, None)
        baseline_seconds = round(perf_counter() - started, 3)
        started = perf_counter()
        with Session(engine) as session:
            found = retrieve(session, case.question)
        rag = answer_question(case.question, grounded_contexts(found))
        result = CaseResult(
            id=case.id,
            question=case.question,
            source=case.source,
            facts=case.facts,
            retrieved=[
                RetrievedChunk(
                    id=chunk.metadata["chunk_id"], similarity=round(score, 4)
                )
                for chunk, score in found
            ],
            baseline=baseline,
            baseline_seconds=baseline_seconds,
            rag=rag,
            rag_seconds=round(perf_counter() - started, 3),
        )
        rows.append(result)
        logger.info(
            "%s source=%s citations=%s insufficient=%s",
            case.id,
            case.source,
            rag.citations,
            rag.insufficient,
        )

    positive = [row for row in rows if row.source is not None]
    negative = [row for row in rows if row.source is None]
    all_citations = [
        (row.source, citation) for row in rows for citation in row.rag.citations
    ]
    metrics = {
        "top_3_hit": (
            sum(
                row.source in {chunk.id for chunk in row.retrieved} for row in positive
            ),
            len(positive),
        ),
        "rag_citation_precision": (
            sum(expected == actual for expected, actual in all_citations),
            len(all_citations),
        ),
        "rag_citation_coverage": (
            sum(row.source in row.rag.citations for row in positive),
            len(positive),
        ),
    }
    for mode in ("baseline", "rag"):
        unknown = [row.baseline if mode == "baseline" else row.rag for row in negative]
        known = [
            (row, row.baseline if mode == "baseline" else row.rag) for row in positive
        ]
        metrics[f"{mode}_no_answer"] = (
            sum(answer.insufficient for answer in unknown),
            len(unknown),
        )
        metrics[f"{mode}_key_facts"] = (
            sum(
                not answer.insufficient and matches_facts(row, answer.answer)
                for row, answer in known
            ),
            len(known),
        )
    return EvaluationReport(
        chat_model=settings.OLLAMA_CHAT_MODEL,
        embedding_model=settings.OLLAMA_EMBEDDING_MODEL,
        minimum_cosine_similarity=MIN_SIMILARITY,
        minimum_top_similarity=MIN_TOP_SIMILARITY,
        top_k=TOP_K,
        metrics=metrics,
        cases=rows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare direct Ollama answers with PostgreSQL/pgvector RAG"
    )
    parser.add_argument("--output", type=Path, default=Path("evaluation/results.json"))
    parser.add_argument("--limit", type=int)
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logger = logging.getLogger(__name__)
    cases = [
        Case.model_validate(case)
        for case in json.loads(QUESTIONS.read_text(encoding="utf-8"))
    ]
    if arguments.limit is not None:
        if arguments.limit < 1:
            parser.error("--limit must be positive")
        cases = cases[: arguments.limit]
    result = measure(cases)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    for name, (matches, total) in result.metrics.items():
        logger.info("%s: %s/%s", name, matches, total)
    logger.info("Wrote %s", arguments.output)


if __name__ == "__main__":
    main()
