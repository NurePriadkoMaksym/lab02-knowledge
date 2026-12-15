"""Розбиття нотатки на фрагменти за заголовками другого рівня.

Правила:
1. Межі фрагментів - заголовки "## " (розділи нотатки). Розділ - смислова
   одиниця, і посилання [[Нотатка#Розділ]] вказує саме на нього.
2. Текст до першого "## " (вступ після "# Заголовок") - окремий розділ "Вступ".
3. Розділ довший за chunk_chars ділиться за абзацами (порожніми рядками),
   абзац довший за chunk_chars - жорстко за символами.
4. До тексту для ембедингу додається контекст "Нотатка / Розділ", щоб короткий
   фрагмент (таблиця, список) не втрачав зміст.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .vault import Note

INTRO_SECTION = "Вступ"
_H2_RE = re.compile(r"^##\s+(.+?)\s*$", re.M)
_H1_RE = re.compile(r"^#\s+.+$", re.M)


@dataclass
class Chunk:
    id: str
    note_path: str
    note_title: str
    section: str
    index: int
    text: str            # чистий текст фрагмента (повертається агенту)

    @property
    def citation(self) -> str:
        if self.section and self.section != INTRO_SECTION:
            return f"[[{self.note_title}#{self.section}]]"
        return f"[[{self.note_title}]]"

    @property
    def embed_text(self) -> str:
        return f"{self.note_title} / {self.section}\n{self.text}"


def split_sections(body: str) -> list[tuple[str, str]]:
    """[(назва розділу, текст розділу)] у порядку появи; порожні розділи пропускаються."""
    body = _H1_RE.sub("", body, count=1)
    sections: list[tuple[str, str]] = []
    matches = list(_H2_RE.finditer(body))
    intro = body[: matches[0].start()] if matches else body
    if intro.strip():
        sections.append((INTRO_SECTION, intro.strip()))
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        text = body[match.end():end].strip()
        if text:
            sections.append((match.group(1).strip(), text))
    return sections


def _split_long(text: str, chunk_chars: int) -> list[str]:
    if len(text) <= chunk_chars:
        return [text]
    parts: list[str] = []
    current = ""
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        while len(para) > chunk_chars:                     # надто довгий абзац
            if current:
                parts.append(current)
                current = ""
            cut = para.rfind(" ", 0, chunk_chars)
            cut = cut if cut > chunk_chars // 2 else chunk_chars
            parts.append(para[:cut].strip())
            para = para[cut:].strip()
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= chunk_chars:
            current = candidate
        else:
            parts.append(current)
            current = para
    if current:
        parts.append(current)
    return parts


def chunk_note(note: Note, chunk_chars: int = 1200) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, text in split_sections(note.body):
        for piece in _split_long(text, chunk_chars):
            chunks.append(Chunk(
                id=f"{note.path}::{len(chunks)}",
                note_path=note.path,
                note_title=note.title,
                section=section,
                index=len(chunks),
                text=piece,
            ))
    return chunks
