"""Читання сховища Obsidian: властивості (frontmatter), вікі-посилання, безпечні шляхи."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import frontmatter

from .config import EXCLUDED_DIRS

# [[Нотатка]], [[Нотатка#Розділ]], [[Нотатка|підпис]], [[Нотатка#Розділ|підпис]]
WIKILINK_RE = re.compile(r"\[\[([^\[\]|#]+)(?:#([^\[\]|]+))?(?:\|[^\[\]]*)?\]\]")


class VaultPathError(ValueError):
    """Шлях до нотатки виходить за межі сховища або вказує на заборонене місце."""


@dataclass
class Note:
    path: str                      # відносний шлях у POSIX-формі: "04-Рішення/JWT і refresh token.md"
    title: str                     # назва файлу без .md - так її бачить Obsidian
    folder: str
    tags: list[str]
    source: str
    updated: str
    body: str                      # текст без frontmatter
    links: list[str] = field(default_factory=list)
    content_hash: str = ""

    @property
    def wikilink(self) -> str:
        return f"[[{self.title}]]"


def extract_links(text: str) -> list[str]:
    """Повертає унікальні цілі вікі-посилань у порядку появи (без розділів і підписів)."""
    seen: list[str] = []
    for match in WIKILINK_RE.finditer(text):
        target = match.group(1).strip()
        if target and target not in seen:
            seen.append(target)
    return seen


def _as_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _as_tags(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [part for part in re.split(r"[,\s]+", value) if part]
    return [str(tag).lstrip("#").strip() for tag in value if str(tag).strip()]


def parse_note(vault: Path, file: Path) -> Note:
    raw = file.read_bytes()
    post = frontmatter.loads(raw.decode("utf-8"))
    rel = file.relative_to(vault).as_posix()
    return Note(
        path=rel,
        title=file.stem,
        folder=file.parent.relative_to(vault).as_posix() if file.parent != vault else "",
        tags=_as_tags(post.metadata.get("tags")),
        source=_as_str(post.metadata.get("source")),
        updated=_as_str(post.metadata.get("updated")),
        body=post.content,
        links=extract_links(post.content),
        content_hash=hashlib.sha256(raw).hexdigest(),
    )


def _is_excluded(rel_parts: tuple[str, ...]) -> bool:
    return any(part in EXCLUDED_DIRS or part.startswith(".") for part in rel_parts[:-1])


def iter_note_files(vault: Path) -> list[Path]:
    vault = Path(vault)
    files = []
    for file in sorted(vault.rglob("*.md")):
        if _is_excluded(file.relative_to(vault).parts):
            continue
        files.append(file)
    return files


def load_vault(vault: Path, skip_tags: set[str] | None = None) -> list[Note]:
    """Читає всі нотатки сховища. Нотатки з тегом index (карта сховища) за замовчуванням пропускаються."""
    skip_tags = {"index"} if skip_tags is None else skip_tags
    notes = [parse_note(Path(vault), f) for f in iter_note_files(Path(vault))]
    return [n for n in notes if not skip_tags.intersection(n.tags)]


def resolve_note_path(vault: Path, name: str) -> Path:
    """Перетворює назву або відносний шлях нотатки на файл усередині сховища.

    Приймає "JWT і refresh token", "[[JWT і refresh token#Розділ]]",
    "04-Рішення/JWT і refresh token.md". Відхиляє абсолютні шляхи, "..",
    службові папки і все, що після resolve() опиняється поза сховищем.
    """
    vault = Path(vault).resolve()
    cleaned = name.strip()
    match = WIKILINK_RE.fullmatch(cleaned)
    if match:
        cleaned = match.group(1).strip()
    cleaned = cleaned.split("#", 1)[0].strip().replace("\\", "/")
    if not cleaned:
        raise VaultPathError("empty note name")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned) or ".." in cleaned.split("/"):
        raise VaultPathError(f"path outside the vault is not allowed: {name!r}")

    if "/" in cleaned:                                   # відносний шлях
        candidate = (vault / cleaned)
        if candidate.suffix != ".md":
            candidate = candidate.with_name(candidate.name + ".md")
    else:                                                # пошук за назвою нотатки
        title = cleaned[:-3] if cleaned.endswith(".md") else cleaned
        matches = [f for f in iter_note_files(vault) if f.stem.casefold() == title.casefold()]
        if not matches:
            raise FileNotFoundError(f"note not found: {name!r}")
        candidate = matches[0]

    resolved = candidate.resolve()
    if not resolved.is_relative_to(vault):
        raise VaultPathError(f"path outside the vault is not allowed: {name!r}")
    if _is_excluded(resolved.relative_to(vault).parts):
        raise VaultPathError(f"service folder is not readable: {name!r}")
    if not resolved.is_file():
        raise FileNotFoundError(f"note not found: {name!r}")
    return resolved


def section_titles(note: Note) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"^##\s+(.+?)\s*$", note.body, re.M)]
