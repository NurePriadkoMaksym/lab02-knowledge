"""Інкрементна індексація сховища в Chroma.

Для кожної нотатки в метаданих фрагментів зберігається SHA-256 файлу (note_hash).
Під час запуску:
  - нотатка нова                 -> фрагменти додаються;
  - хеш змінився                 -> старі фрагменти видаляються, нові додаються;
  - хеш той самий                -> нотатка пропускається (ембединги не рахуються);
  - нотатки більше немає у сховищі -> її фрагменти видаляються.

Запуск:  uv run python -m kb.indexer [--rebuild] [--vault PATH]
"""
from __future__ import annotations

import argparse
import time
from collections import defaultdict
from pathlib import Path

from .chunker import chunk_note
from .config import CHUNK_CHARS, KB_COLLECTION, KB_VAULT
from .vault import load_vault


def tag_key(tag: str) -> str:
    """Тег у метаданих Chroma: булеве поле tag_<назва> (фільтр where={"tag_x": True})."""
    return "tag_" + tag.replace("-", "_").replace("/", "_")


def _existing_hashes(collection) -> dict[str, tuple[str, list[str]]]:
    data = collection.get(include=["metadatas"])
    by_note: dict[str, list[str]] = defaultdict(list)
    hashes: dict[str, str] = {}
    for chunk_id, meta in zip(data["ids"], data["metadatas"]):
        by_note[meta["note_path"]].append(chunk_id)
        hashes[meta["note_path"]] = meta.get("note_hash", "")
    return {path: (hashes[path], ids) for path, ids in by_note.items()}


def index_vault(vault: Path, collection, embedder, chunk_chars: int = CHUNK_CHARS) -> dict:
    stats = {"notes_total": 0, "added": 0, "updated": 0, "unchanged": 0, "deleted": 0,
             "chunks_added": 0, "chunks_deleted": 0, "embed_calls_texts": 0}
    existing = _existing_hashes(collection)
    notes = load_vault(vault)
    stats["notes_total"] = len(notes)
    seen = set()

    for note in notes:
        seen.add(note.path)
        old = existing.get(note.path)
        if old and old[0] == note.content_hash:
            stats["unchanged"] += 1
            continue
        if old:
            collection.delete(ids=old[1])
            stats["chunks_deleted"] += len(old[1])
            stats["updated"] += 1
        else:
            stats["added"] += 1
        chunks = chunk_note(note, chunk_chars)
        if not chunks:
            continue
        vectors = embedder.embed_documents([c.embed_text for c in chunks])
        stats["embed_calls_texts"] += len(chunks)
        metadatas = []
        for c in chunks:
            meta = {"note_path": c.note_path, "note_title": c.note_title, "section": c.section,
                    "chunk_index": c.index, "note_hash": note.content_hash,
                    "folder": note.folder, "tags": ",".join(note.tags),
                    "source": note.source[:500], "updated": note.updated}
            meta.update({tag_key(t): True for t in note.tags})
            metadatas.append(meta)
        collection.add(ids=[c.id for c in chunks], embeddings=vectors,
                       documents=[c.text for c in chunks], metadatas=metadatas)
        stats["chunks_added"] += len(chunks)

    for path, (_, ids) in existing.items():
        if path not in seen:
            collection.delete(ids=ids)
            stats["deleted"] += 1
            stats["chunks_deleted"] += len(ids)
    stats["chunks_in_collection"] = collection.count()
    return stats


def main() -> None:
    from .embedder import make_embedder
    from .store import get_client, open_collection, reset_collection

    parser = argparse.ArgumentParser(description="Індексація сховища Obsidian у Chroma")
    parser.add_argument("--vault", default=str(KB_VAULT))
    parser.add_argument("--collection", default=KB_COLLECTION)
    parser.add_argument("--embed-model", default=None)
    parser.add_argument("--rebuild", action="store_true", help="видалити колекцію і побудувати заново")
    args = parser.parse_args()

    client = get_client()
    if args.rebuild:
        reset_collection(client, args.collection)
    embedder = make_embedder(args.embed_model)
    collection = open_collection(client, embedder, args.collection)
    started = time.perf_counter()
    stats = index_vault(Path(args.vault), collection, embedder)
    stats["seconds"] = round(time.perf_counter() - started, 2)
    print(f"vault: {args.vault}")
    print(f"collection: {args.collection} ({embedder.model_name}/{embedder.dim}, cosine)")
    for key, value in stats.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
