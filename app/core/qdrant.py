from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
import logging

logger = logging.getLogger(__name__)

qdrant_client = QdrantClient("localhost", port=6335)

COLLECTION_NAME = "workspace_knowledge"

def ensure_collection_exists():
    """Ensures our semantic vector index exists on startup."""
    try:
        collections = qdrant_client.get_collections().collections
        exists = any(c.name == COLLECTION_NAME for c in collections)

        if not exists:
            qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=384, distance=Distance.COSINE)
            )
            logger.info(f"Created Qdrant Vector Collection: {COLLECTION_NAME}")

    except Exception as e:
        logger.error(f"Qdrant Error: {e}")