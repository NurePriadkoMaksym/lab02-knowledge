"""Guardrail: модель пропонує, програма вирішує."""
from .errors import DecisionError

# Простір дій ЛР 2 (білий список): обов'язкові і необов'язкові аргументи.
ALLOWED_ACTIONS: dict[str, set[str]] = {
    "search_knowledge": {"query"},
    "read_note": {"name"},
    "write_note": {"title", "content"},      # просунуто: лише Inbox/ і з підтвердженням
    "finish": {"answer"},
}
OPTIONAL_ARGS: dict[str, set[str]] = {
    "search_knowledge": {"tag"},
}
MAX_ARG_CHARS = 4000


def validate_decision(decision: dict, allowed: dict[str, set[str]] | None = None) -> None:
    allowed = ALLOWED_ACTIONS if allowed is None else allowed
    if not isinstance(decision, dict):
        raise DecisionError("decision must be a JSON object")
    action = decision.get("action")
    if action not in allowed:
        raise DecisionError(f"unknown action: {action!r}; allowed: {sorted(allowed)}")
    arguments = decision.get("arguments")
    if not isinstance(arguments, dict):
        raise DecisionError("arguments must be a JSON object")
    required = allowed[action]
    optional = OPTIONAL_ARGS.get(action, set())
    missing = required - arguments.keys()
    if missing:
        raise DecisionError(f"missing arguments for {action}: {sorted(missing)}")
    extra = arguments.keys() - required - optional
    if extra:
        raise DecisionError(f"unexpected arguments for {action}: {sorted(extra)}")
    for key, value in arguments.items():
        if key in optional and value in (None, ""):
            continue
        if not isinstance(value, str) or not value.strip():
            raise DecisionError(f"argument {key!r} must be a non-empty string")
        if len(value) > MAX_ARG_CHARS and action != "finish":
            raise DecisionError(f"argument {key!r} is too long")
