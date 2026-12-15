"""Моделі ембедингів.

Документи і запити кодуються з різними типами задачі: RETRIEVAL_DOCUMENT для
фрагментів і RETRIEVAL_QUERY для запитів. Асиметричні ембединги краще зводять
коротке питання з довшим фрагментом, що на нього відповідає.
"""
from __future__ import annotations

import hashlib
import math
import re
import time
from typing import Protocol

from .config import EMBED_DIM, EMBED_MODEL


class Embedder(Protocol):
    model_name: str
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class GeminiEmbedder:
    """gemini-embedding-001 з task_type; для моделей без task_type - префікси (prefix_mode)."""

    BATCH = 50

    def __init__(self, model_name: str = EMBED_MODEL, dim: int = EMBED_DIM,
                 prefix_mode: bool = False, client=None):
        self.model_name = model_name
        self.dim = dim
        self.prefix_mode = prefix_mode
        self._client = client

    @property
    def client(self):
        if self._client is None:
            from google import genai
            self._client = genai.Client()
        return self._client

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH):
            batch = texts[start:start + self.BATCH]
            config = types.EmbedContentConfig(output_dimensionality=self.dim)
            if self.prefix_mode:
                batch = [self._prefix(t, task_type) for t in batch]
            else:
                config.task_type = task_type
            if self.prefix_mode:
                # gemini-embedding-2 (мультимодальна) об'єднує список contents в ОДИН вектор,
                # тому кожен текст кодується окремим викликом.
                for text in batch:
                    vectors.append(self._call([text], config)[0])
            else:
                vectors.extend(self._call(batch, config))
        return vectors

    def _call(self, contents: list[str], config) -> list[list[float]]:
        for attempt in range(8):
            try:
                result = self.client.models.embed_content(
                    model=self.model_name, contents=contents, config=config)
                break
            except Exception as exc:                      # 429/503: пауза і повтор
                msg = str(exc)
                # gemini-embedding-2 на безкоштовному ключі періодично відповідає 403 (billing)
                flaky_403 = "403" in msg and "billing" in msg
                if attempt == 7 or not ("429" in msg or "503" in msg or flaky_403):
                    raise
                time.sleep(3 * (attempt + 1) if flaky_403 else 15 * (attempt + 1))
        vectors = [list(e.values) for e in result.embeddings]
        if len(vectors) != len(contents):
            raise RuntimeError(f"{self.model_name}: expected {len(contents)} vectors, got {len(vectors)}")
        return vectors

    @staticmethod
    def _prefix(text: str, task_type: str) -> str:
        if task_type == "RETRIEVAL_QUERY":
            return f"task: search result | query: {text}"
        return f"title: none | text: {text}"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


class ChromaDefaultEmbedder:
    """Стандартна модель Chroma all-MiniLM-L6-v2 (ONNX, локально). Типів задачі не має."""

    def __init__(self):
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        self._fn = DefaultEmbeddingFunction()
        self.model_name = "all-MiniLM-L6-v2"
        self.dim = 384

    def embed_documents(self, texts):
        return [list(map(float, v)) for v in self._fn(texts)]

    def embed_query(self, text):
        return self.embed_documents([text])[0]


class HashEmbedder:
    """Детермінований офлайн-ембедер для модульних тестів (без звернень до API).

    Мішок слів: кожне слово хешується в один із dim вимірів, вектор нормується.
    Тексти з однаковими словами отримують близькі вектори.
    """

    def __init__(self, dim: int = 64, model_name: str = "hash-bow"):
        self.dim = dim
        self.model_name = model_name

    def _vec(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            bucket = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dim
            vec[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


def make_embedder(name: str | None = None) -> Embedder:
    name = name or EMBED_MODEL
    if name == "all-MiniLM-L6-v2":
        return ChromaDefaultEmbedder()
    if name == "gemini-embedding-2":
        return GeminiEmbedder(model_name=name, prefix_mode=True)
    return GeminiEmbedder(model_name=name)
