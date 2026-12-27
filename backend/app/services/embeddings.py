import hashlib
import math
import re
from typing import List, Literal, Protocol

from app.core.config import Settings

EMBEDDING_DIM = 768
TaskType = Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: List[str], task_type: TaskType) -> List[List[float]]: ...


class LocalEmbeddingProvider:
    """Deterministic normalized 768-dim hashing embedder for offline APP_ENV=dev."""

    def embed_texts(self, texts: List[str], task_type: TaskType) -> List[List[float]]:
        if task_type not in ("RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"):
            raise ValueError(f"Unsupported task_type: {task_type}")
        vectors: List[List[float]] = []
        for text in texts:
            vec = [0.0] * EMBEDDING_DIM
            tokens = _TOKEN_RE.findall((text or "").lower())
            if not tokens:
                vec[0] = 1.0
                vectors.append(vec)
                continue
            for token in tokens:
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "big") % EMBEDDING_DIM
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([round(v / norm, 6) for v in vec])
        return vectors


class VertexAIEmbeddingProvider:
    """Vertex AI Embeddings client enforcing 768 dimensions and explicit task_type (BL-006)."""

    def __init__(
        self,
        model_name: str,
        project: str,
        location: str,
        client=None,
    ) -> None:
        self._model_name = model_name
        self._project = project
        self._location = location
        self._client = client

    def _get_client(self):
        if self._client is None:
            from google import genai  # lazy import for local dev

            self._client = genai.Client(
                vertexai=True,
                project=self._project,
                location=self._location,
            )
        return self._client

    def embed_texts(self, texts: List[str], task_type: TaskType) -> List[List[float]]:
        if task_type not in ("RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"):
            raise ValueError(f"Unsupported task_type: {task_type}")
        if not texts:
            return []

        from google.genai import types  # lazy import for local dev

        client = self._get_client()
        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=EMBEDDING_DIM,
        )
        response = client.models.embed_content(
            model=self._model_name,
            contents=texts,
            config=config,
        )
        vectors = [list(e.values) for e in response.embeddings]
        for vec in vectors:
            if len(vec) != EMBEDDING_DIM:
                raise RuntimeError(
                    f"Expected {EMBEDDING_DIM}-dim embedding, got {len(vec)}."
                )
        return vectors


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.APP_ENV == "dev":
        return LocalEmbeddingProvider()
    return VertexAIEmbeddingProvider(
        model_name=settings.VERTEX_EMBEDDING_MODEL,
        project=settings.GOOGLE_CLOUD_PROJECT,
        location=settings.VERTEX_AI_LOCATION,
    )
