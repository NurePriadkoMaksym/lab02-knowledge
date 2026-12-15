"""Оркестрація: цикл Observe -> Reason -> Validate -> Act -> Update -> Evaluate."""
import time
from collections.abc import Callable

from kb.vault import VaultPathError

from .errors import DecisionError
from .state import AgentState
from .validator import ALLOWED_ACTIONS, validate_decision

# Обґрунтування: типовий запит B = 2-3 search_knowledge + 1 read_note + finish = 5 кроків;
# ще 2 кроки - запас на виправлення відхилених рішень (ERROR) і уточнювальний пошук.
MAX_STEPS = 7
MAX_LLM_CALLS = 9

DecideFn = Callable[[str, list[str], int, int], dict]


def execute_action(decision: dict, state: AgentState, kb, confirm=None) -> str | None:
    """Dispatcher: перетворює перевірене рішення на виклик дії бази знань."""
    action = decision["action"]
    args = decision["arguments"]
    try:
        if action == "search_knowledge":
            return kb.search_knowledge(args["query"], tag=args.get("tag") or None)
        if action == "read_note":
            return kb.read_note(args["name"])
        if action == "write_note":
            if confirm is None:
                raise DecisionError("write_note is disabled in this run (no human confirmation)")
            return kb.write_note(args["title"], args["content"], confirm)
    except (VaultPathError, FileNotFoundError) as exc:
        raise DecisionError(str(exc)) from exc
    if action == "finish":
        state.final_answer = args["answer"]
        state.finished = True
        state.stop_reason = "finish"
        return None
    raise DecisionError(f"no handler for action {action!r}")


def _short(text: str | None, limit: int = 400) -> str:
    if text is None:
        return ""
    text = text.replace("\n", " ")
    return text if len(text) <= limit else text[:limit] + " ..."


def print_step(record: dict) -> None:
    print(f"\nSTEP {record['step']}")
    print(f"  ACTION: {record['action']} {record['arguments'] or ''}")
    if record.get("decision_summary"):
        print(f"  DECISION: {record['decision_summary']}")
    if record["observation"] is not None:
        print(f"  OBSERVATION: {_short(record['observation'])}")


def _stop(state: AgentState, reason: str, text: str) -> None:
    state.finished = True
    state.stop_reason = reason
    state.final_answer = text


def run_agent(goal: str, decide: DecideFn | None = None, kb=None,
              max_steps: int = MAX_STEPS, max_llm_calls: int = MAX_LLM_CALLS,
              allowed_actions: dict | None = None, confirm=None, verbose: bool = True) -> AgentState:
    if decide is None:
        from .reasoning import get_decision
        decide = get_decision
    if kb is None:
        from kb.tools import open_default_kb
        kb = open_default_kb()
    if allowed_actions is None:   # write_note доступна лише з підтвердженням людини
        allowed_actions = ALLOWED_ACTIONS if confirm else {
            k: v for k, v in ALLOWED_ACTIONS.items() if k != "write_note"}

    state = AgentState(goal=goal)
    while not state.finished:
        # EVALUATE (бюджет): ліміти перевіряють до нового виклику LLM
        if state.step >= max_steps:
            _stop(state, "max_steps",
                  f"Агент зупинився: вичерпано ліміт кроків ({max_steps}) "
                  "без фінальної відповіді.")
            break
        if state.llm_calls >= max_llm_calls:
            _stop(state, "max_llm_calls",
                  f"Агент зупинився: вичерпано ліміт викликів моделі ({max_llm_calls}).")
            break

        state.step += 1
        record: dict = {"step": state.step}
        decision: dict | None = None
        started = time.perf_counter()
        try:
            state.llm_calls += 1                                       # OBSERVE + REASON
            decision = decide(state.goal, state.observations, state.step, max_steps)
            validate_decision(decision, allowed_actions)               # VALIDATE
            observation = execute_action(decision, state, kb, confirm)  # ACT
            record.update(action=decision["action"],
                          arguments=decision["arguments"],
                          decision_summary=decision.get("decision_summary", ""))
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися
            observation = f"ERROR: {exc}"
            record.update(action="rejected", arguments=None,
                          decision_summary="", rejected=decision)
        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None:
            state.observations.append(observation)                     # UPDATE STATE
        if verbose:
            print_step(record)
    return state
