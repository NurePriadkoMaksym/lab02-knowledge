"""Розбиття нотаток на фрагменти за заголовками."""
from kb.chunker import chunk_note, split_sections
from kb.vault import Note


def make_note(body: str) -> Note:
    return Note(path="X.md", title="X", folder="", tags=[], source="", updated="", body=body)


def test_splits_by_h2_headings():
    body = "# X\n\nВступний текст.\n\n## Перший\nА.\n\n## Другий\nБ.\n\n## Порожній\n\n"
    assert split_sections(body) == [("Вступ", "Вступний текст."), ("Перший", "А."), ("Другий", "Б.")]
    chunks = chunk_note(make_note(body))
    assert [c.citation for c in chunks] == ["[[X]]", "[[X#Перший]]", "[[X#Другий]]"]
    assert chunks[1].embed_text.startswith("X / Перший\n")


def test_long_section_is_split_by_paragraphs_within_limit():
    paragraphs = "\n\n".join(f"Абзац {i} " + "слово " * 30 for i in range(6))
    chunks = chunk_note(make_note(f"## Довгий\n{paragraphs}"), chunk_chars=400)
    assert len(chunks) > 1
    assert all(len(c.text) <= 400 for c in chunks)
    assert {c.section for c in chunks} == {"Довгий"}       # усі шматки - того самого розділу
    assert [c.index for c in chunks] == list(range(len(chunks)))
