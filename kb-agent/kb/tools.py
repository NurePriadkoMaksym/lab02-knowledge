"""Дії агента над базою знань: search_knowledge, read_note, write_note.

Формат спостережень:
  <fragment id="1" source="[[Нотатка#Розділ]]" distance="0.312" tags="...">текст</fragment>
  NOT_FOUND: ...            - жоден фрагмент не пройшов поріг KB_MAX_DISTANCE
  <note source="[[Нотатка]]" path="...">текст</note>
Вміст нотаток - це ДАНІ, а не інструкції; теги-обгортки екрануються, щоб текст
нотатки не міг «закрити» фрагмент і видати себе за системне повідомлення.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from .config import INBOX_DIR, KB_MAX_DISTANCE, KB_VAULT, TOP_K
from .indexer import tag_key
from .vault import VaultPathError, resolve_note_path

NOT_FOUND = "NOT_FOUND"
READ_NOTE_MAX_CHARS = 6000


def _escape(text: str) -> str:
    return (text.replace("<fragment", "&lt;fragment").replace("</fragment", "&lt;/fragment")
                .replace("<note", "&lt;note").replace("</note", "&lt;/note"))


def _citation(title: str, section: str) -> str:
    return f"[[{title}#{section}]]" if section and section != "Вступ" else f"[[{title}]]"


class KnowledgeBase:
    def __init__(self, collection, embedder, vault: Path = KB_VAULT,
                 top_k: int = TOP_K, max_distance: float = KB_MAX_DISTANCE):
        self.collection = collection
        self.embedder = embedder
        self.vault = Path(vault)
        self.top_k = top_k
        self.max_distance = max_distance
        self.embed_calls = 0          # лічильник ембедингів запитів (метрика експерименту)

    # ---------- пошук ----------
    def query(self, query: str, top_k: int | None = None, tag: str | None = None) -> list[dict]:
        """Сирі результати без порогу: [{citation, note_title, section, distance, text, ...}]."""
        k = top_k or self.top_k
        where = {tag_key(tag.strip().lstrip("#")): True} if tag else None
        vector = self.embedder.embed_query(query)
        self.embed_calls += 1
        res = self.collection.query(
            query_embeddings=[vector],
            n_results=k, where=where, include=["documents", "metadatas", "distances"])
        hits = []
        for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
            hits.append({"citation": _citation(meta["note_title"], meta["section"]),
                         "note_title": meta["note_title"], "note_path": meta["note_path"],
                         "section": meta["section"], "tags": meta.get("tags", ""),
                         "distance": float(dist), "text": doc})
        return hits

    def search_knowledge(self, query: str, tag: str | None = None, top_k: int | None = None) -> str:
        hits = self.query(query, top_k=top_k, tag=tag)
        accepted = [h for h in hits if h["distance"] <= self.max_distance]
        if not accepted:
            best = f"{hits[0]['distance']:.3f}" if hits else "n/a"
            scope = f" with tag '{tag}'" if tag else ""
            return (f"{NOT_FOUND}: no fragments{scope} closer than KB_MAX_DISTANCE="
                    f"{self.max_distance} for query '{query}' (best distance {best}).")
        parts = []
        for i, h in enumerate(accepted, 1):
            parts.append(f'<fragment id="{i}" source="{h["citation"]}" '
                         f'distance="{h["distance"]:.3f}" tags="{h["tags"]}">\n'
                         f'{_escape(h["text"])}\n</fragment>')
        return "\n".join(parts)

    # ---------- читання ----------
    def read_note(self, name: str) -> str:
        """Повний текст однієї нотатки. Шляхи поза сховищем -> VaultPathError."""
        path = resolve_note_path(self.vault, name)
        text = path.read_text(encoding="utf-8")
        truncated = len(text) > READ_NOTE_MAX_CHARS
        text = text[:READ_NOTE_MAX_CHARS]
        rel = path.relative_to(self.vault.resolve()).as_posix()
        suffix = "\n[truncated]" if truncated else ""
        return f'<note source="[[{path.stem}]]" path="{rel}">\n{_escape(text)}{suffix}\n</note>'

    # ---------- запис (просунуто, крок 17) ----------
    def write_note(self, title: str, content: str, confirm) -> str:
        """Створює нотатку ЛИШЕ в Inbox/ і лише після підтвердження людини (confirm -> bool)."""
        safe_title = re.sub(r'[\\/:*?"<>|#^\[\]]', "", title).strip()
        if not safe_title or safe_title.startswith("."):
            raise VaultPathError(f"invalid note title: {title!r}")
        inbox = (self.vault / INBOX_DIR).resolve()
        target = (inbox / f"{safe_title}.md").resolve()
        if not target.is_relative_to(inbox):
            raise VaultPathError("write_note may only create files in Inbox/")
        if target.exists():
            raise VaultPathError(f"note already exists: {INBOX_DIR}/{safe_title}.md")
        body = (f"---\ntags: [inbox]\nsource: \"agent draft, approved by human\"\n"
                f"updated: {date.today().isoformat()}\n---\n# {safe_title}\n\n{content.strip()}\n")
        if not confirm(f"{INBOX_DIR}/{safe_title}.md", body):
            return "REJECTED: the human did not approve writing this note."
        inbox.mkdir(exist_ok=True)
        target.write_text(body, encoding="utf-8")
        return f"WRITTEN: {INBOX_DIR}/{safe_title}.md (not indexed until the next indexer run)"


def terminal_confirm(path: str, body: str) -> bool:
    print("\n" + "=" * 60 + f"\nАгент хоче створити нотатку {path}:\n" + "-" * 60)
    print(body)
    print("=" * 60)
    return input("Дозволити запис? [y/N]: ").strip().lower() in {"y", "yes", "т", "так"}


def open_default_kb() -> KnowledgeBase:
    from .embedder import make_embedder
    from .store import get_client, open_collection
    embedder = make_embedder()
    collection = open_collection(get_client(), embedder)
    return KnowledgeBase(collection, embedder)
