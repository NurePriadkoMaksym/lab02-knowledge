"""Інкрементна індексація і контроль моделі ембедингів."""
import chromadb
import pytest
from chromadb.config import Settings

from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import EmbedderMismatch, open_collection


def test_incremental_reindex(vault, collection, embedder):
    first = index_vault(vault, collection, embedder)
    assert (first["added"], first["updated"], first["deleted"]) == (3, 0, 0)
    total = collection.count()
    assert total == first["chunks_added"] == 6

    second = index_vault(vault, collection, embedder)             # без змін
    assert second["unchanged"] == 3 and second["chunks_added"] == 0

    note = vault / "Вимоги" / "Канбан.md"
    note.write_text(note.read_text(encoding="utf-8") + "\n## Нове\nДодано розділ.\n", encoding="utf-8")
    third = index_vault(vault, collection, embedder)              # редагування
    assert (third["updated"], third["unchanged"]) == (1, 2)
    assert third["chunks_deleted"] == 2 and third["chunks_added"] == 3
    assert collection.count() == total + 1

    (vault / "Безпека" / "JWT.md").unlink()
    fourth = index_vault(vault, collection, embedder)             # видалення
    assert fourth["deleted"] == 1
    assert not collection.get(where={"note_title": "JWT"})["ids"]


def test_embedder_mismatch_is_detected(embedder):
    client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
    open_collection(client, embedder, name="mismatch")
    with pytest.raises(EmbedderMismatch):
        open_collection(client, HashEmbedder(dim=64), name="mismatch")    # інша EMBED_DIM
