"""Збирає docs/REPORT.docx з docs/REPORT.md (спрощений Markdown: заголовки, абзаци,
списки, таблиці, блоки коду). Запуск: uv run --with python-docx python docs/build_report.py"""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).parent
SRC, OUT = HERE / "REPORT.md", HERE / "REPORT.docx"
FONT = "Times New Roman"


def set_font(run, size=14, bold=None, italic=None, name=FONT):
    run.font.name = name
    run.font.size = Pt(size)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_inline(par, text, size=14):
    """**жирний** і `код` усередині абзацу."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            set_font(par.add_run(part[2:-2]), size, bold=True)
        elif part.startswith("`"):
            set_font(par.add_run(part[1:-1]), size - 2, name="Consolas")
        else:
            set_font(par.add_run(part), size)


def para(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True, size=14, space_after=0):
    p = doc.add_paragraph()
    p.alignment = align
    fmt = p.paragraph_format
    fmt.first_line_indent = Cm(1.25) if indent else None
    fmt.line_spacing = 1.5
    fmt.space_after = Pt(space_after)
    if text:
        add_inline(p, text, size)
    return p


def title_page(doc):
    c = WD_ALIGN_PARAGRAPH.CENTER
    for line in ["МІНІСТЕРСТВО ОСВІТИ І НАУКИ УКРАЇНИ",
                 "ХАРКІВСЬКИЙ НАЦІОНАЛЬНИЙ УНІВЕРСИТЕТ РАДІОЕЛЕКТРОНІКИ", "",
                 "Кафедра «Програмна інженерія»", "", "", "", ""]:
        para(doc, line, c, False)
    p = para(doc, "", c, False)
    set_font(p.add_run("ЗВІТ"), 16, bold=True)
    for line in ["з лабораторної роботи №2",
                 "з дисципліни «Штучний інтелект у програмній інженерії»", "", "", "", ""]:
        para(doc, line, c, False)
    t = doc.add_table(rows=3, cols=2)
    for i, (a, b) in enumerate([("Виконав:", "Перевірив:"),
                                ("ст. гр. ПЗПІ-23-4", "Доцент кафедри ПІ"),
                                ("Прядко М. А.", "Каук В. І.")]):
        for j, txt in enumerate((a, b)):
            cell = t.cell(i, j)
            cell.paragraphs[0].alignment = (WD_ALIGN_PARAGRAPH.LEFT if j == 0
                                            else WD_ALIGN_PARAGRAPH.RIGHT)
            set_font(cell.paragraphs[0].add_run(txt), 14)
    for _ in range(6):
        para(doc, "", c, False)
    p = para(doc, "Харків 2026", c, False)
    p.add_run().add_break(WD_BREAK.PAGE)


def add_table(doc, rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [r for r in cells if not all(set(c) <= set("-: ") for c in r)]
    t = doc.add_table(rows=len(cells), cols=len(cells[0]))
    t.style = "Table Grid"
    for i, row in enumerate(cells):
        for j, txt in enumerate(row[:len(cells[0])]):
            p = t.cell(i, j).paragraphs[0]
            if i == 0:
                set_font(p.add_run(txt.replace("**", "")), 11, bold=True)
            else:
                add_inline(p, txt, 11)
    para(doc, "", indent=False)


def add_code(doc, lines):
    for line in lines:
        p = doc.add_paragraph()
        fmt = p.paragraph_format
        fmt.space_after = Pt(0)
        fmt.line_spacing = 1.0
        set_font(p.add_run(line), 9, name="Consolas")
    para(doc, "", indent=False)


def add_slot(doc, text):
    """Місце для скріншота: підказка з командою і порожня рамка."""
    p = para(doc, "", WD_ALIGN_PARAGRAPH.LEFT, False)
    set_font(p.add_run("Місце для скріншота. "), 12, bold=True, italic=True)
    for part in re.split(r"(`[^`]+`)", text):
        if part.startswith("`"):
            set_font(p.add_run(part[1:-1]), 11, name="Consolas")
        elif part:
            set_font(p.add_run(part), 12, italic=True)
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    row = t.rows[0]
    row.height = Cm(7)
    row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin, sec.right_margin = Cm(2.5), Cm(1.5)
    sec.top_margin = sec.bottom_margin = Cm(2)
    title_page(doc)

    lines = SRC.read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("# "))
    i = start
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            add_code(doc, lines[i + 1:j])
            i = j + 1
            continue
        if line.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            add_table(doc, lines[i:j])
            i = j
            continue
        if line.startswith("# "):
            p = para(doc, "", WD_ALIGN_PARAGRAPH.CENTER, False, space_after=6)
            set_font(p.add_run(line[2:]), 14, bold=True)
        elif line.startswith("## "):
            p = para(doc, "", WD_ALIGN_PARAGRAPH.LEFT, True, space_after=6)
            set_font(p.add_run(line[3:]), 14, bold=True)
        elif line.startswith("> СКРІНШОТ:"):
            add_slot(doc, line[len("> СКРІНШОТ:"):].strip())
        elif re.match(r"^Рисунок \d+ – ", line):
            para(doc, line.strip(), WD_ALIGN_PARAGRAPH.CENTER, False, space_after=6)
        elif re.match(r"^\s*(- |\d+\. )", line):
            indent = len(line) - len(line.lstrip())
            p = para(doc, line.strip(), indent=False)
            p.paragraph_format.left_indent = Cm(1.25 + indent * 0.3)
        elif line.strip() and line.strip() != "---":
            para(doc, line.strip())
        i += 1
    doc.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    main()
