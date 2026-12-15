"""Повторний запуск агента для одного запиту експерименту (після зміни інструкції).

Запуск: uv run python -m eval.rerun C
"""
import json
import sys
import time

from kb.config import KB_VAULT, PROJECT_DIR


def main(qtype: str) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from agent.loop import run_agent
    from eval.citations import check_answer, vault_index
    from eval.experiment import QUERIES

    t = time.perf_counter()
    state = run_agent(QUERIES[qtype])
    seconds = round(time.perf_counter() - t, 2)
    observations = [r["observation"] for r in state.trace if r.get("observation")]
    trace = {"mode": "agent", "goal": QUERIES[qtype], "stop_reason": state.stop_reason,
             "steps": state.step, "llm_calls": state.llm_calls, "seconds": seconds,
             "final_answer": state.final_answer, "trace": state.trace,
             "citations": check_answer(state.final_answer, vault_index(KB_VAULT), observations)}
    out = PROJECT_DIR / "results" / "traces" / f"exp_{qtype}_v2.json"
    out.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nFINAL ANSWER:\n{state.final_answer}\n\nsteps={state.step} time={seconds}s saved: {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "C")
