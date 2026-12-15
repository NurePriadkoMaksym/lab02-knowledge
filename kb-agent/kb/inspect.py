"""Перегляд фрагментів однієї нотатки в колекції (для пояснення меж розбиття).

Запуск: uv run python -m kb.inspect "JWT і refresh token"
        uv run python -m kb.inspect --search "хто видаляє завдання" [--tag security] [--threshold 0.3]
"""
import argparse
import sys


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from kb.tools import open_default_kb
    parser = argparse.ArgumentParser()
    parser.add_argument("note", nargs="?")
    parser.add_argument("--search")
    parser.add_argument("--tag")
    parser.add_argument("--threshold", type=float)
    args = parser.parse_args()
    kb = open_default_kb()
    if args.search:
        if args.threshold is not None:
            kb.max_distance = args.threshold
        print(kb.search_knowledge(args.search, tag=args.tag))
        return
    data = kb.collection.get(where={"note_title": args.note}, include=["documents", "metadatas"])
    rows = sorted(zip(data["metadatas"], data["documents"]), key=lambda r: r[0]["chunk_index"])
    for meta, doc in rows:
        print(f"--- #{meta['chunk_index']} [{meta['section']}] {len(doc)} chars")
        print(doc)
    print(f"\n{len(rows)} fragments")


if __name__ == "__main__":
    main()
