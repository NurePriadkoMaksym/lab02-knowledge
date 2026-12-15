"""Читання сховища: властивості, посилання, захист шляхів."""
import pytest

from kb.vault import VaultPathError, extract_links, load_vault, resolve_note_path


def test_reads_properties_and_links(vault):
    notes = {n.title: n for n in load_vault(vault)}
    assert set(notes) == {"JWT", "Ролі", "Канбан"}          # Templates/ не читається
    jwt = notes["JWT"]
    assert jwt.tags == ["security", "auth"]
    assert jwt.source == "TaskyBE Program.cs"
    assert jwt.updated == "2026-12-15"                    # дата YAML -> ISO-рядок
    assert jwt.folder == "Безпека"
    assert notes["Ролі"].links == ["JWT"]                 # [[JWT#Ротація]] -> ціль "JWT"


def test_extract_links_variants():
    text = "[[A]] [[B#Розділ]] [[C|підпис]] [[D#X|Y]] [[A]]"
    assert extract_links(text) == ["A", "B", "C", "D"]


@pytest.mark.parametrize("bad", [
    "../secret.md", "../secret", "Безпека/../../secret.md", "..\\secret.md",
    "C:/Windows/win.ini", "/etc/passwd", "Templates/Шаблон.md",
])
def test_rejects_paths_outside_vault(vault, bad):
    with pytest.raises(VaultPathError):
        resolve_note_path(vault, bad)


def test_resolves_title_wikilink_and_relative_path(vault):
    assert resolve_note_path(vault, "JWT").name == "JWT.md"
    assert resolve_note_path(vault, "[[Ролі#Правила]]").name == "Ролі.md"
    assert resolve_note_path(vault, "Вимоги/Канбан.md").name == "Канбан.md"
    with pytest.raises(FileNotFoundError):
        resolve_note_path(vault, "Немає такої нотатки")
