"""Валідатор: простір дій ЛР 2."""
import pytest

from agent.errors import DecisionError
from agent.reasoning import parse_decision
from agent.validator import validate_decision


@pytest.mark.parametrize("decision", [
    {"action": "search_knowledge", "arguments": {"query": "ролі"}},
    {"action": "search_knowledge", "arguments": {"query": "ролі", "tag": "security"}},
    {"action": "read_note", "arguments": {"name": "Ролі в команді"}},
    {"action": "finish", "arguments": {"answer": "Відповідь [[Ролі в команді]]"}},
])
def test_accepts_known_actions(decision):
    validate_decision(decision)


@pytest.mark.parametrize("decision, message", [
    ({"action": "lookup_isolation_level", "arguments": {"name": "x"}}, "unknown action"),  # дія ЛР 1
    ({"action": "run_shell", "arguments": {"cmd": "rm -rf /"}}, "unknown action"),
    ({"action": None, "arguments": {}}, "unknown action"),
    ({"action": "read_note", "arguments": "Ролі"}, "must be a JSON object"),
    ({"action": "search_knowledge", "arguments": {}}, "missing arguments"),
    ({"action": "search_knowledge", "arguments": {"query": "x", "limit": "100"}}, "unexpected"),
    ({"action": "read_note", "arguments": {"name": "   "}}, "non-empty string"),
])
def test_rejects_invalid_decisions(decision, message):
    with pytest.raises(DecisionError, match=message):
        validate_decision(decision)


def test_write_note_can_be_removed_from_action_space():
    allowed = {"search_knowledge": {"query"}, "finish": {"answer"}}
    with pytest.raises(DecisionError, match="unknown action"):
        validate_decision({"action": "write_note", "arguments": {"title": "a", "content": "b"}}, allowed)


def test_parse_decision_rejects_non_json():
    with pytest.raises(DecisionError):
        parse_decision("not json")
    with pytest.raises(DecisionError):
        parse_decision("[1, 2]")
