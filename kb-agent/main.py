import argparse
import json
import time
from pathlib import Path

from agent.loop import MAX_STEPS, run_agent


def save_trace(state, mode: str = "agent", directory: str = "traces", embedding_calls=None) -> Path:
    Path(directory).mkdir(exist_ok=True)
    path = Path(directory) / f"trace_{time.strftime('%Y%m%d_%H%M%S')}.json"
    payload = {
        "mode": mode,
        "goal": state.goal,
        "stop_reason": state.stop_reason,
        "steps": state.step,
        "llm_calls": state.llm_calls,
        "embedding_calls": embedding_calls,
        "final_answer": state.final_answer,
        "trace": state.trace,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Агент з базою знань Obsidian/Chroma (ЛР 2)")
    parser.add_argument("goal", help="питання в лапках")
    parser.add_argument("--mode", choices=["agent", "rag", "oneshot"], default="agent")
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS,
                        help="ліміт кроків (для демонстрації зупинки)")
    parser.add_argument("--allow-write", action="store_true",
                        help="дозволити write_note (Inbox/, з підтвердженням у терміналі)")
    args = parser.parse_args()

    started = time.perf_counter()
    if args.mode == "oneshot":
        from baseline import one_shot_answer
        print(one_shot_answer(args.goal))
        print(f"\n[one-shot] LLM calls: 1, time: {time.perf_counter() - started:.2f} s")
        return
    if args.mode == "rag":
        from baseline import naive_rag_answer
        from kb.tools import open_default_kb
        kb = open_default_kb()
        answer, context = naive_rag_answer(args.goal, kb)
        print("CONTEXT:\n" + context[:1500] + ("..." if len(context) > 1500 else ""))
        print("\nANSWER:\n" + answer)
        print(f"\n[rag] searches: 1, LLM calls: 1, embedding calls: {kb.embed_calls}, time: {time.perf_counter() - started:.2f} s")
        return

    confirm = None
    if args.allow_write:
        from kb.tools import terminal_confirm
        confirm = terminal_confirm
    from kb.tools import open_default_kb
    kb = open_default_kb()
    state = run_agent(args.goal, kb=kb, max_steps=args.max_steps, confirm=confirm)
    print("\nFINAL ANSWER:\n" + (state.final_answer or ""))
    print(f"\n[agent] steps: {state.step}, LLM calls: {state.llm_calls}, "
          f"embedding calls: {kb.embed_calls}, stop: {state.stop_reason}, time: {time.perf_counter() - started:.2f} s")
    print(f"trace saved: {save_trace(state, embedding_calls=kb.embed_calls)}")


if __name__ == "__main__":
    main()
