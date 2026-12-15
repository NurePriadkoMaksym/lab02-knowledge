"""Експеримент: 5 запитів типів A-E у трьох режимах (oneshot, rag, agent).

Автоматично фіксуються: виклики LLM, дії бази знань, час, посилання та їх
дійсність (eval.citations). Правильність (0-2) і галюцинації оцінюються
вручну за еталоном у нотатках (див. docs/REPORT.md).

Запуск (~25 викликів API): uv run python -m eval.experiment
Результат: results/experiment_raw.json (v2: типи A-E за МВ), results/traces/exp_<тип>.json
"""
from __future__ import annotations

import json
import sys
import time

from kb.config import KB_VAULT, PROJECT_DIR

QUERIES = {
    # A - один факт з однієї нотатки
    "A": "Скільки діє токен доступу в Tasky і як зберігається refresh token?",
    # B - синтез двох-трьох нотаток
    "B": "Що відбувається, коли завдання переміщують в іншу колонку дошки, і хто може це завдання видалити?",
    # C - деталь, якої немає в найближчому фрагменті; потрібна вся нотатка
    "C": "Перелічи всі розбіжності між пояснювальною запискою і кодом Tasky та що з кожною з них потрібно зробити.",
    # D - питання за темою, відповіді на яке в базі немає
    "D": "Як налаштувати WIP-ліміти для колонок канбан-дошки в Tasky?",
    # E - факт, специфічний для цієї бази, якого модель не може знати
    "E": "Скільки днів діє запрошення до команди в Tasky і як зберігається його токен?",
}
PAUSE = 4


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from agent.loop import run_agent
    from baseline import naive_rag_answer, one_shot_answer
    from eval.citations import check_answer, vault_index
    from kb.tools import open_default_kb

    kb = open_default_kb()
    index = vault_index(KB_VAULT)
    out_dir = PROJECT_DIR / "results"
    (out_dir / "traces").mkdir(parents=True, exist_ok=True)
    results = []

    def save():
        (out_dir / "experiment_raw.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    for qtype, query in QUERIES.items():
        print(f"\n>>> {qtype}: {query}")
        t = time.perf_counter()
        answer = one_shot_answer(query)
        results.append({"type": qtype, "system": "oneshot", "query": query, "answer": answer,
                        "llm_calls": 1, "kb_actions": 0, "embed_calls": 0, "seconds": round(time.perf_counter() - t, 2),
                        "citations": check_answer(answer, index)})
        save(); time.sleep(PAUSE)

        t = time.perf_counter()
        kb.embed_calls = 0
        answer, context = naive_rag_answer(query, kb)
        results.append({"type": qtype, "system": "rag", "query": query, "answer": answer,
                        "context_not_found": context.startswith("NOT_FOUND"),
                        "llm_calls": 1, "kb_actions": 1, "embed_calls": kb.embed_calls, "seconds": round(time.perf_counter() - t, 2),
                        "citations": check_answer(answer, index, [context])})
        save(); time.sleep(PAUSE)

        t = time.perf_counter()
        kb.embed_calls = 0
        state = run_agent(query, kb=kb, verbose=False)
        seconds = round(time.perf_counter() - t, 2)
        observations = [r["observation"] for r in state.trace if r.get("observation")]
        trace = {"mode": "agent", "goal": query, "stop_reason": state.stop_reason,
                 "steps": state.step, "llm_calls": state.llm_calls, "embedding_calls": kb.embed_calls,
                 "final_answer": state.final_answer, "trace": state.trace}
        (out_dir / "traces" / f"exp_{qtype}.json").write_text(
            json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
        results.append({"type": qtype, "system": "agent", "query": query, "answer": state.final_answer,
                        "llm_calls": state.llm_calls, "embed_calls": kb.embed_calls,
                        "kb_actions": sum(1 for r in state.trace
                                          if r["action"] in ("search_knowledge", "read_note")),
                        "actions": [r["action"] for r in state.trace],
                        "stop_reason": state.stop_reason, "seconds": seconds,
                        "citations": check_answer(state.final_answer, index, observations)})
        save(); time.sleep(PAUSE)
        for r in results[-3:]:
            c = r["citations"]
            print(f"  {r['system']:8} calls={r['llm_calls']} kb={r['kb_actions']} t={r['seconds']}s "
                  f"emb={r['embed_calls']} cit={c['valid']}/{c['total']}")
    print(f"\nsaved: {out_dir / 'experiment_raw.json'}")


if __name__ == "__main__":
    main()
