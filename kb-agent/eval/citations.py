"""Перевірка посилань у відповідях агента (трасуваннях).

Для кожного посилання [[Нотатка]] або [[Нотатка#Розділ]] у final_answer:
  valid    - нотатка існує у сховищі і (якщо вказано) має розділ "## Розділ";
  grounded - нотатку агент справді бачив у спостереженнях цього трасування
             (фрагмент source="[[Нотатка..." або результат read_note).
Обґрунтованість = частка дійсних посилань серед усіх.

Запуск: uv run python -m eval.citations traces/trace_*.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from kb.config import KB_VAULT
from kb.vault import WIKILINK_RE, load_vault, section_titles


def vault_index(vault: Path) -> dict[str, set[str]]:
    return {n.title: set(section_titles(n)) for n in load_vault(vault, skip_tags=set())}


def check_answer(answer: str, index: dict[str, set[str]], observations: list[str] | None = None) -> dict:
    seen_text = "\n".join(observations or [])
    seen_notes = set(re.findall(r'source="\[\[([^\]#|]+)', seen_text))
    links = []
    for m in WIKILINK_RE.finditer(answer or ""):
        note, section = m.group(1).strip(), (m.group(2) or "").strip()
        exists = note in index
        section_ok = (not section) or (exists and section in index[note])
        links.append({"link": m.group(0), "note": note, "section": section,
                      "valid": exists and section_ok,
                      "reason": "" if exists and section_ok else
                                ("no such note" if not exists else "no such section"),
                      "grounded": note in seen_notes if observations is not None else None})
    valid = sum(link["valid"] for link in links)
    return {"total": len(links), "valid": valid,
            "share_valid": round(valid / len(links), 3) if links else None,
            "grounded": sum(1 for link in links if link["grounded"]),
            "links": links}


def check_trace(path: Path, index: dict[str, set[str]]) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    observations = [r["observation"] for r in data.get("trace", []) if r.get("observation")]
    result = check_answer(data.get("final_answer", ""), index, observations)
    result["trace"] = str(path)
    result["actions"] = [r["action"] for r in data.get("trace", [])]
    return result


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not argv:
        print("usage: python -m eval.citations TRACE.json [TRACE.json ...]")
        return 2
    index = vault_index(KB_VAULT)
    all_ok = True
    for arg in argv:
        r = check_trace(Path(arg), index)
        print(f"\n== {r['trace']}")
        print(f"   actions: {' -> '.join(r['actions'])}")
        print(f"   citations: {r['total']}, valid: {r['valid']}, grounded in trace: {r['grounded']}, "
              f"share valid: {r['share_valid']}")
        for link in r["links"]:
            mark = "OK " if link["valid"] else "BAD"
            g = "seen" if link["grounded"] else "NOT SEEN"
            print(f"   [{mark}] {link['link']} ({g}) {link['reason']}")
        if r["total"] == 0 or r["valid"] < r["total"]:
            all_ok = False
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
