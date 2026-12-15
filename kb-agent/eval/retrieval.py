"""Оцінювання пошуку: hit@k, MRR і таблиця калібрування порогу KB_MAX_DISTANCE.

hit@k  - частка запитів «у базі», для яких серед перших k фрагментів є фрагмент
         з очікуваної нотатки.
MRR    - середнє 1/rank першого релевантного фрагмента (rank серед перших 10;
         0, якщо релевантного немає).
Хибне прийняття - запит «поза базою», для якого найближчий фрагмент має відстань
         <= порогу (агент отримав би нерелевантні фрагменти замість NOT_FOUND).

Запуск: uv run python -m eval.retrieval [--embed-model M] [--collection C] [--k 4]
Результат: results/retrieval_<collection>.md і .json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from kb.config import KB_COLLECTION, KB_MAX_DISTANCE, KB_VAULT, PROJECT_DIR

SET_PATH = Path(__file__).with_name("retrieval_set.json")
DEPTH = 10
THRESHOLDS = [round(0.25 + 0.025 * i, 3) for i in range(15)]      # 0.250 ... 0.600


def evaluate(kb, queries: list[dict], k: int = 4) -> dict:
    rows = []
    for q in queries:
        hits = kb.query(q["query"], top_k=DEPTH)
        titles = [h["note_title"] for h in hits]
        rank = next((i + 1 for i, t in enumerate(titles) if t in q["expected"]), None)
        rows.append({
            "id": q["id"], "query": q["query"], "in_base": bool(q["expected"]),
            "expected": q["expected"], "top": titles[:k],
            "top1_distance": round(hits[0]["distance"], 4) if hits else None,
            "rank": rank,
            "relevant_distance": round(hits[rank - 1]["distance"], 4) if rank else None,
            "hit": bool(rank and rank <= k),
        })
    inside = [r for r in rows if r["in_base"]]
    outside = [r for r in rows if not r["in_base"]]
    calibration = []
    for t in THRESHOLDS:
        calibration.append({
            "threshold": t,
            # запит у базі обслужено: релевантний фрагмент у top-k і проходить поріг
            "in_base_answered": sum(1 for r in inside if r["hit"] and r["relevant_distance"] <= t),
            # запит у базі отримав NOT_FOUND (top-1 не пройшов поріг)
            "in_base_not_found": sum(1 for r in inside if r["top1_distance"] > t),
            "false_accepts": sum(1 for r in outside if r["top1_distance"] <= t),
        })
    return {
        "k": k, "n_in_base": len(inside), "n_out_of_base": len(outside),
        "hit_at_k": round(sum(r["hit"] for r in inside) / len(inside), 3),
        "mrr": round(sum(1 / r["rank"] for r in inside if r["rank"]) / len(inside), 3),
        "max_in_base_relevant_distance": max((r["relevant_distance"] for r in inside
                                              if r["relevant_distance"] is not None), default=None),
        "in_base_without_relevant_in_top10": sum(1 for r in inside if r["rank"] is None),
        "min_out_of_base_distance": min(r["top1_distance"] for r in outside) if outside else None,
        "rows": rows, "calibration": calibration,
    }


def to_markdown(result: dict, model: str, threshold: float) -> str:
    k = result["k"]
    lines = [f"# Оцінювання пошуку ({model})", "",
             f"- запитів у базі: {result['n_in_base']}, поза базою: {result['n_out_of_base']}",
             f"- hit@{k}: **{result['hit_at_k']}**; MRR: **{result['mrr']}**",
             f"- найбільша відстань релевантного фрагмента (у базі): {result['max_in_base_relevant_distance']}"
             f" (запитів без релевантного фрагмента в top-10: {result['in_base_without_relevant_in_top10']})",
             f"- найменша top-1 відстань для запитів поза базою: {result['min_out_of_base_distance']}",
             f"- хибні прийняття при поточному порозі {threshold}: "
             f"{sum(1 for r in result['rows'] if not r['in_base'] and r['top1_distance'] <= threshold)}",
             "", "## Запити", "",
             "| id | у базі | top-1 відстань | rank | 1/rank | hit@4 | top-1 нотатка |",
             "|---|---|---|---|---|---|---|"]
    for r in result["rows"]:
        rr = f"{1 / r['rank']:.3f}" if r["rank"] else "0"
        top1 = r["top"][0] if r["top"] else ""
        lines.append(f"| {r['id']} | {'так' if r['in_base'] else 'ні'} | {r['top1_distance']} | "
                     f"{r['rank'] or '—'} | {rr if r['in_base'] else '—'} | "
                     f"{('так' if r['hit'] else 'ні') if r['in_base'] else '—'} | {top1} |")
    lines += ["", "## Калібрування порогу KB_MAX_DISTANCE", "",
              "| поріг | у базі: відповідь знайдено | у базі: NOT_FOUND | поза базою: хибні прийняття |",
              "|---|---|---|---|"]
    for c in result["calibration"]:
        mark = " ←" if abs(c["threshold"] - threshold) < 1e-9 else ""
        lines.append(f"| {c['threshold']:.3f}{mark} | {c['in_base_answered']}/{result['n_in_base']} | "
                     f"{c['in_base_not_found']} | {c['false_accepts']}/{result['n_out_of_base']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    from kb.embedder import make_embedder
    from kb.store import get_client, open_collection
    from kb.tools import KnowledgeBase

    parser = argparse.ArgumentParser()
    parser.add_argument("--embed-model", default=None)
    parser.add_argument("--collection", default=KB_COLLECTION)
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--threshold", type=float, default=KB_MAX_DISTANCE)
    args = parser.parse_args()

    embedder = make_embedder(args.embed_model)
    kb = KnowledgeBase(open_collection(get_client(), embedder, args.collection), embedder,
                       vault=KB_VAULT)
    queries = json.loads(SET_PATH.read_text(encoding="utf-8"))["queries"]
    result = evaluate(kb, queries, k=args.k)
    out = PROJECT_DIR / "results"
    out.mkdir(exist_ok=True)
    (out / f"retrieval_{args.collection}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    md = to_markdown(result, f"{embedder.model_name}/{embedder.dim}", args.threshold)
    (out / f"retrieval_{args.collection}.md").write_text(md, encoding="utf-8")
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
