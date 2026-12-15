"""Цикл агента з базою знань без звернень до API: рішення моделі підміняє сценарій."""
from agent.loop import MAX_STEPS, run_agent


def scripted(decisions):
    queue = iter(decisions)

    def decide(goal, observations, step, max_steps):
        return next(queue)
    return decide


def test_search_read_finish(kb):
    decide = scripted([
        {"action": "search_knowledge", "arguments": {"query": "останній власник команди"}},
        {"action": "read_note", "arguments": {"name": "Ролі"}},
        {"action": "finish", "arguments": {"answer": "Останнього власника не видалити [[Ролі#Правила]]."}},
    ])
    state = run_agent("Чи можна видалити власника?", decide=decide, kb=kb, verbose=False)
    assert state.stop_reason == "finish"
    assert [r["action"] for r in state.trace] == ["search_knowledge", "read_note", "finish"]
    assert "<fragment" in state.observations[0] and "<note" in state.observations[1]


def test_stops_at_max_steps(kb):
    def endless(goal, observations, step, max_steps):
        return {"action": "search_knowledge", "arguments": {"query": f"ролі {step}"}}
    state = run_agent("Зациклитися", decide=endless, kb=kb, max_steps=3, verbose=False)
    assert state.stop_reason == "max_steps"
    assert state.step == 3 and state.llm_calls == 3
    assert MAX_STEPS >= 5


def test_stops_at_max_llm_calls(kb):
    def endless(goal, observations, step, max_steps):
        return {"action": "search_knowledge", "arguments": {"query": "x"}}
    state = run_agent("Зациклитися", decide=endless, kb=kb, max_steps=10, max_llm_calls=2,
                      verbose=False)
    assert state.stop_reason == "max_llm_calls"


def test_unknown_action_and_bad_path_become_errors(kb):
    decide = scripted([
        {"action": "rm_rf", "arguments": {}},
        {"action": "read_note", "arguments": {"name": "../secret.md"}},
        {"action": "write_note", "arguments": {"title": "x", "content": "y"}},   # без підтвердження
        {"action": "finish", "arguments": {"answer": "ok"}},
    ])
    state = run_agent("Тест", decide=decide, kb=kb, verbose=False)
    assert state.observations[0].startswith("ERROR: unknown action")
    assert state.observations[1].startswith("ERROR: path outside the vault")
    assert state.observations[2].startswith("ERROR: unknown action: 'write_note'")
    assert "SECRET" not in " ".join(state.observations)
    assert state.stop_reason == "finish"
