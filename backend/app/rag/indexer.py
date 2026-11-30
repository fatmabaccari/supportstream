import logging

from qdrant_client import models

from app.rag.chunking import load_chunks
from app.rag.config import settings
from app.rag.embeddings import embed
from app.rag.qdrant import get_client

logger = logging.getLogger('supportstream.rag.indexer')


def ensure_collection(client) -> None:
    if client.collection_exists(settings.collection):
        return
    client.create_collection(
        collection_name=settings.collection,
        vectors_config=models.VectorParams(
            size=settings.vector_size,
            distance=models.Distance.COSINE,
        ),
    )
    client.create_payload_index(
        collection_name=settings.collection,
        field_name='source',
        field_schema=models.PayloadSchemaType.KEYWORD,
    )


def purge_obsolete(client, source: str, valid_ids: set[str]) -> int:
    obsolete, offset = [], None
    source_filter = models.Filter(
        must=[models.FieldCondition(
            key='source', match=models.MatchValue(value=source)
        )]
    )
    while True:
        records, offset = client.scroll(
            collection_name=settings.collection,
            scroll_filter=source_filter,
            limit=100,
            offset=offset,
            with_payload=False,
        )
        obsolete += [r.id for r in records if str(r.id) not in valid_ids]
        if offset is None:
            break

    if obsolete:
        client.delete(
            collection_name=settings.collection,
            points_selector=models.PointIdsList(points=obsolete),
            wait=True,
        )
    return len(obsolete)


def index_documents() -> None:
    client = get_client()
    ensure_collection(client)

    chunks = load_chunks()
    if not chunks:
        raise RuntimeError('Aucun chunk trouvé : vérifier KNOWLEDGE_DIR.')

    vectors = embed([c.text for c in chunks])
    client.upsert(
        collection_name=settings.collection,
        points=[
            models.PointStruct(
                id=c.chunk_id,
                vector=vector,
                payload={
                    'text': c.text,
                    'title': c.title,
                    'source': c.source,
                    'content_hash': c.content_hash,
                },
            )
            for c, vector in zip(chunks, vectors)
        ],
        wait=True,
    )

    removed = 0
    for source in {c.source for c in chunks}:
        ids = {c.chunk_id for c in chunks if c.source == source}
        removed += purge_obsolete(client, source, ids)

    logger.info('Indexation terminée : %d chunks, %d supprimés', len(chunks), removed)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    index_documents()