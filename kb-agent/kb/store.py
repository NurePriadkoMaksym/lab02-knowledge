"""Колекція Chroma з косинусною метрикою і контролем моделі ембедингів."""
from __future__ import annotations

import chromadb
from chromadb.config import Settings

from .config import CHROMA_HOST, CHROMA_PATH, CHROMA_PORT, KB_COLLECTION


class EmbedderMismatch(RuntimeError):
    """Колекцію побудовано іншою моделлю ембедингів або іншою розмірністю.

    Вектори різних моделей (або різної довжини) не можна порівнювати, тож
    пошук у такій колекції дав би безглузді відстані. Треба переіндексувати
    (python -m kb.indexer --rebuild) або повернути попередні EMBED_MODEL/EMBED_DIM.
    """


def get_client(path=None, host: str | None = None):
    settings = Settings(anonymized_telemetry=False)
    host = CHROMA_HOST if host is None else host
    if host:                                            # просунуто: chroma run
        return chromadb.HttpClient(host=host, port=CHROMA_PORT, settings=settings)
    return chromadb.PersistentClient(path=str(path or CHROMA_PATH), settings=settings)


def open_collection(client, embedder, name: str = KB_COLLECTION):
    """Відкриває або створює колекцію і перевіряє, що вона зроблена цією ж моделлю."""
    collection = client.get_or_create_collection(
        name=name,
        embedding_function=None,                        # вектори рахуємо самі (task_type)
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"embed_model": embedder.model_name, "embed_dim": embedder.dim},
    )
    meta = collection.metadata or {}
    if meta.get("embed_model") != embedder.model_name or int(meta.get("embed_dim", -1)) != embedder.dim:
        raise EmbedderMismatch(
            f"collection '{name}' was built with {meta.get('embed_model')}/{meta.get('embed_dim')}, "
            f"but current embedder is {embedder.model_name}/{embedder.dim}. "
            "Run `python -m kb.indexer --rebuild`.")
    return collection


def reset_collection(client, name: str = KB_COLLECTION) -> None:
    try:
        client.delete_collection(name)
    except Exception:                                    # колекції ще немає
        pass
