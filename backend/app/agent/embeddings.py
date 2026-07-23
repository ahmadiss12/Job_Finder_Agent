from __future__ import annotations

import logging
import math

from google import genai
from google.genai import types as genai_types

from app.core.config import settings

logger = logging.getLogger(__name__)

# Gemini truncates to this many tokens anyway; trimming client-side keeps requests small.
MAX_CHARS_PER_TEXT = 8000
BATCH_SIZE = 100

_client: genai.Client | None = None


class EmbeddingUnavailable(RuntimeError):
    """Raised when embeddings can't be produced (no key, quota, network). Callers
    degrade to keyword-only scoring instead of failing the run."""


def _get_client() -> genai.Client:
    global _client

    if not settings.gemini_api_key or settings.gemini_api_key == "your-gemini-api-key":
        raise EmbeddingUnavailable("GEMINI_API_KEY is not configured.")

    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)

    return _client


def get_client() -> genai.Client:
    """Shared google-genai client for the whole agent. `generation.py` reuses this
    exact client — same SDK, same API key, a different call on it — and re-wraps the
    EmbeddingUnavailable this raises as GenerationUnavailable. Keeping one door in
    means there is only ever one place that decides the key is missing."""
    return _get_client()


def _normalize(vector: list[float]) -> list[float]:
    """Gemini embeddings are only unit-normalized at the full 3072 dimensions; at our
    768 they aren't, and cosine math assumes unit vectors."""
    norm = math.sqrt(sum(value * value for value in vector))

    if norm == 0:
        return vector

    return [value / norm for value in vector]


def embed_texts(texts: list[str], task_type: str) -> list[list[float]]:
    """task_type is RETRIEVAL_DOCUMENT for job postings going into the catalog,
    RETRIEVAL_QUERY for the user's preference profile searching against them."""
    if not texts:
        return []

    client = _get_client()
    vectors: list[list[float]] = []

    for start in range(0, len(texts), BATCH_SIZE):
        batch = [text[:MAX_CHARS_PER_TEXT] for text in texts[start : start + BATCH_SIZE]]

        try:
            response = client.models.embed_content(
                model="gemini-embedding-001",
                contents=batch,
                config=genai_types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=settings.embedding_dimensions,
                ),
            )
        except Exception as error:
            raise EmbeddingUnavailable(f"Gemini embedding request failed: {error}") from error

        if response.embeddings is None or len(response.embeddings) != len(batch):
            raise EmbeddingUnavailable("Gemini returned an unexpected embedding count.")

        vectors.extend(_normalize(list(embedding.values)) for embedding in response.embeddings)

    return vectors


def embed_documents(texts: list[str]) -> list[list[float]]:
    return embed_texts(texts, task_type="RETRIEVAL_DOCUMENT")


def embed_query(text: str) -> list[float]:
    return embed_texts([text], task_type="RETRIEVAL_QUERY")[0]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Both inputs are unit vectors, so the dot product is the cosine."""
    return sum(x * y for x, y in zip(a, b))
