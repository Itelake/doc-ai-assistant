import voyageai
from app.config import settings

_client = voyageai.Client(api_key=settings.VOYAGE_API_KEY)

EMBEDDING_MODEL = "voyage-multilingual-2"


def embed_texts(texts: list[str], input_type: str = "document") -> list[list[float]]:
    result = _client.embed(texts, model=EMBEDDING_MODEL, input_type=input_type)
    return result.embeddings


def embed_query(text: str) -> list[float]:
    return embed_texts([text], input_type="query")[0]