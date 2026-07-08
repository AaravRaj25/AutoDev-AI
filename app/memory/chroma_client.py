"""ChromaDB wrapper providing embedding storage and similarity search.

Collections are namespaced per memory type (task_history, code_history,
agent_memory, conversation_memory) so retrieval can be scoped cheaply.
Uses ChromaDB's default embedding function (all-MiniLM-L6-v2, local ONNX)
so the platform works without an embeddings API key; swap in
OpenAIEmbeddingFunction if higher-quality embeddings are desired.
"""
import uuid
from functools import lru_cache
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ChromaMemoryClient:
    """Thin, typed wrapper around a persistent ChromaDB client."""

    def __init__(self) -> None:
        self._client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIR,
            settings=ChromaSettings(anonymized_telemetry=False),
        )

    def _collection_name(self, memory_type: str) -> str:
        return f"{settings.CHROMA_COLLECTION_PREFIX}_{memory_type}"

    def _get_or_create_collection(self, memory_type: str):
        return self._client.get_or_create_collection(
            name=self._collection_name(memory_type),
            metadata={"hnsw:space": "cosine"},
        )

    def add_memory(
        self,
        memory_type: str,
        text: str,
        metadata: dict[str, Any],
        doc_id: str | None = None,
    ) -> str:
        """Embed and store a memory document. Returns the chroma document id."""
        collection = self._get_or_create_collection(memory_type)
        doc_id = doc_id or str(uuid.uuid4())
        collection.add(documents=[text], metadatas=[metadata], ids=[doc_id])
        logger.info("memory_added", memory_type=memory_type, doc_id=doc_id)
        return doc_id

    def query(
        self,
        memory_type: str,
        query_text: str,
        top_k: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Similarity search within a memory-type collection."""
        collection = self._get_or_create_collection(memory_type)
        result = collection.query(
            query_texts=[query_text],
            n_results=top_k,
            where=where,
        )
        matches: list[dict[str, Any]] = []
        ids = result.get("ids", [[]])[0]
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        dists = result.get("distances", [[]])[0]
        for i in range(len(ids)):
            matches.append(
                {
                    "chroma_id": ids[i],
                    "text": docs[i],
                    "metadata": metas[i],
                    "distance": dists[i],
                }
            )
        return matches

    def delete_memory(self, memory_type: str, doc_id: str) -> None:
        collection = self._get_or_create_collection(memory_type)
        collection.delete(ids=[doc_id])


@lru_cache
def get_chroma_client() -> ChromaMemoryClient:
    return ChromaMemoryClient()
