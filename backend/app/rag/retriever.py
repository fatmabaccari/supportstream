from dataclasses import dataclass

from app.rag.config import settings
from app.rag.embeddings import embed
from app.rag.qdrant import get_client


@dataclass(frozen=True)
class Passage:
    text: str
    source: str
    title: str
    score: float


def retrieve_context(question: str, limit: int | None = None) -> list[Passage]:
    vector = embed([question])[0]

    points = get_client().query_points(
        collection_name=settings.collection,
        query=vector,
        limit=limit or settings.top_k,
        score_threshold=settings.min_score,
        with_payload=True,
    ).points

    return [
        Passage(
            text=p.payload['text'],
            source=p.payload['source'],
            title=p.payload.get('title', ''),
            score=p.score,
        )
        for p in points
        if p.payload
    ]