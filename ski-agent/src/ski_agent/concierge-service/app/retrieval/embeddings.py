"""Embedding provider for Resort RAG.

The retrievers depend only on the ``Embedder`` Protocol, never on FastEmbed.
``FastEmbedEmbedder`` loads the ONNX model ONCE (in ``__init__``); create it at
service startup and share it. The ingestion script uses the same class and the
same ``RAG_EMBEDDING_MODEL``, and every stored row records ``embedding_model``,
so documents and queries are always embedded by the same model.

Embedding is CPU-bound and synchronous: async callers use ``embed_query_async``
(``asyncio.to_thread``) so the event loop is never blocked.

Configuration (environment):
    RAG_EMBEDDING_MODEL       default sentence-transformers/all-MiniLM-L6-v2 (384 dimensions)
    RAG_EMBEDDING_CACHE_DIR   model cache; default $FASTEMBED_CACHE_PATH or ~/.cache/fastembed.
                              The first load downloads the model (~90 MB) from Hugging Face;
                              later loads read the cache. FastEmbed's own default is the system
                              temp dir, which EC2 can wipe, hence the persistent default here.
    RAG_EMBEDDING_THREADS     ONNX Runtime threads; default: the library's choice
"""

from __future__ import annotations

import asyncio
import math
import os
from dataclasses import dataclass
from typing import Mapping, Protocol, Sequence

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIMENSIONS = 384  # matches VECTOR(384) in resort_documents_schema.sql


class EmbeddingError(RuntimeError):
    """The embedding model could not be loaded or failed to embed."""


class Embedder(Protocol):
    model_name: str   # stored with every document; queries only match rows of the same model
    dimensions: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """One unit-length vector per text (synchronous, CPU-bound)."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """One unit-length vector for a search query (synchronous, CPU-bound)."""
        ...


async def embed_query_async(embedder: Embedder, text: str) -> list[float]:
    """Embed a query in a worker thread, so the event loop keeps serving other jobs."""
    return await asyncio.to_thread(embedder.embed_query, text)


def normalize(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector))
    return [float(x) / norm for x in vector] if norm else [0.0 for _ in vector]


@dataclass(frozen=True)
class EmbeddingConfig:
    model_name: str = DEFAULT_MODEL
    cache_dir: str | None = None
    threads: int | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "EmbeddingConfig":
        env = os.environ if env is None else env
        cache = (env.get("RAG_EMBEDDING_CACHE_DIR") or env.get("FASTEMBED_CACHE_PATH")
                 or os.path.expanduser("~/.cache/fastembed"))
        threads = env.get("RAG_EMBEDDING_THREADS")
        return cls(model_name=env.get("RAG_EMBEDDING_MODEL") or DEFAULT_MODEL,
                   cache_dir=cache, threads=int(threads) if threads else None)


class FastEmbedEmbedder:
    """FastEmbed (ONNX Runtime) text embedder. Loads the model in the constructor."""

    def __init__(self, config: EmbeddingConfig | None = None) -> None:
        config = config or EmbeddingConfig()
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:  # pragma: no cover - dependency is in requirements.txt
            raise EmbeddingError("fastembed is not installed") from exc
        supported = {m["model"]: m for m in TextEmbedding.list_supported_models()}
        if config.model_name not in supported:
            raise EmbeddingError(f"unsupported embedding model: {config.model_name}")
        self.model_name = config.model_name
        self.dimensions = int(supported[config.model_name]["dim"])
        if self.dimensions != EMBEDDING_DIMENSIONS:
            raise EmbeddingError(f"{config.model_name} has {self.dimensions} dimensions; "
                                 f"the resort_documents table stores {EMBEDDING_DIMENSIONS}")
        try:
            self._model = TextEmbedding(config.model_name, cache_dir=config.cache_dir,
                                        threads=config.threads)
        except Exception as exc:
            raise EmbeddingError(f"cannot load embedding model {config.model_name}: {exc}") from exc

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            return [normalize(v.tolist()) for v in self._model.embed(list(texts))]
        except Exception as exc:
            raise EmbeddingError(f"embedding failed: {exc}") from exc

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]
