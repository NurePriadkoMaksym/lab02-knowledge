"""Спільні фікстури: тимчасове сховище, офлайн-ембедер, Chroma в пам'яті (без API)."""
import uuid
from pathlib import Path

import chromadb
import pytest
from chromadb.config import Settings

from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import open_collection
from kb.tools import KnowledgeBase

NOTES = {
    "Безпека/JWT.md": """---
tags: [security, auth]
source: "TaskyBE Program.cs"
updated: 2026-12-15
---
# JWT

## Токен доступу
Access token живе тридцять хвилин і передається в заголовку Bearer. Див. [[Ролі]].

## Ротація
Refresh token зберігається як хеш SHA-256 і замінюється під час оновлення.
""",
    "Вимоги/Ролі.md": """---
tags: [requirements, roles]
source: "Пояснювальна записка, розд. 2"
updated: 2026-12-15
---
# Ролі

## Перелік ролей
Учасник, менеджер і власник команди. Власник створює команду. Див. [[JWT#Ротація]].

## Правила
Останнього власника не можна видалити з команди.
""",
    "Вимоги/Канбан.md": """---
tags: [requirements, kanban]
source: "TeamService.cs"
updated: 2026-12-15
---
# Канбан

## Колонки
Backlog, In Progress, Review і Done задають статус завдання. Див. [[Ролі]].

## Пріоритети
Low, Medium, High, Critical.
""",
    "Templates/Шаблон.md": "---\ntags: []\n---\n# {{title}}\n\n## Розділ\nшаблон\n",
}


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    root = tmp_path / "vault"
    for rel, text in NOTES.items():
        file = root / rel
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    (tmp_path / "secret.md").write_text("SECRET OUTSIDE VAULT", encoding="utf-8")
    return root


@pytest.fixture
def embedder():
    return HashEmbedder(dim=128)


@pytest.fixture
def collection(embedder):
    client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
    return open_collection(client, embedder, name=f"test_{uuid.uuid4().hex[:8]}")


@pytest.fixture
def kb(vault, collection, embedder):
    index_vault(vault, collection, embedder, chunk_chars=400)
    return KnowledgeBase(collection, embedder, vault=vault, top_k=4, max_distance=0.75)
