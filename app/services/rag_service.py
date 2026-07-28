from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import DocumentChunk
from app.services.embedding_service import embed_query


async def search_similar_chunks(
    db: AsyncSession, document_id: int, query: str, limit: int = 5
) -> list[DocumentChunk]:
    query_embedding = embed_query(query)

    result = await db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
        .limit(limit)
    )
    return list(result.all())


def build_context(chunks: list[DocumentChunk]) -> str:
    return "\n\n---\n\n".join(chunk.content for chunk in chunks)