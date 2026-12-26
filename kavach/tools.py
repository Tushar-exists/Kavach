"""Decides whether an agent may make a tool call, and which personal data the tool may see."""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Decision = Literal["allow", "ask", "deny"]
Kind = Literal["aadhaar", "pan", "phone", "email", "card"]


class ToolRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Decision = "allow"
    from_user: list[str] = []  # arguments that must repeat something the user wrote
    personal_data: list[Kind] = []  # what the tool receives unmasked


class Tools(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default: Decision = "ask"
    rules: dict[str, ToolRule] = {}  # a name, or a pattern such as get_*

    def rule_for(self, name: str) -> ToolRule:
        """Deny wins. Then the exact name, then the first pattern that fits."""
        fitting = [rule for pattern, rule in self.rules.items() if fnmatchcase(name, pattern)]
        denied = next((rule for rule in fitting if rule.action == "deny"), None)
        exact = self.rules.get(name)
        return denied or exact or next(iter(fitting), None) or ToolRule(action=self.default)


@dataclass(frozen=True)
class Judged:
    name: str
    decision: Decision
    reason: str  # names the argument, never its value
    personal_data: tuple[Kind, ...] = ()


def name_and_arguments(call: dict) -> tuple[str, str]:
    inner = call.get("function") or call.get("custom") or call
    text = inner.get("arguments", inner.get("input"))
    return str(inner.get("name") or ""), text if isinstance(text, str) else json.dumps(text)


def judge(tools: Tools, call: dict, trusted: str) -> Judged:
    """`trusted` is what the user and the developer wrote. Tool results are never part of it."""
    name, text = name_and_arguments(call)
    rule = tools.rule_for(name)
    listed = any(fnmatchcase(name, pattern) for pattern in tools.rules)
    if rule.action != "allow":
        reason = {"ask": "needs a person", "deny": "is not allowed"}[rule.action]
        return Judged(name, rule.action, reason if listed else f"has no rule, so it {reason}")
    if rule.from_user:
        try:
            arguments = json.loads(text or "{}")
        except json.JSONDecodeError:
            arguments = None
        if not isinstance(arguments, dict):
            return Judged(name, "ask", "has arguments that can't be read")
        for argument in rule.from_user:
            if not all(_written_in(v, trusted) for v in _values(arguments.get(argument))):
                return Judged(name, "ask", f"has a value for {argument} that the user never gave")
    return Judged(name, "allow", "", tuple(rule.personal_data))


def _values(value: Any) -> Iterator[str]:
    if isinstance(value, dict | list):
        for inner in value.values() if isinstance(value, dict) else value:
            yield from _values(inner)
    elif value is not None:
        yield str(value)


def _written_in(value: str, text: str) -> bool:
    words, given = _words(value), _words(text)
    if not words or f" {' '.join(words)} " in f" {' '.join(given)} ":
        return True
    # Account numbers are often written in groups. Short values would match by accident.
    joined = "".join(words)
    return len(joined) >= 8 and any(
        "".join(given[start:end]) == joined
        for start in range(len(given))
        for end in range(start + 1, min(len(given), start + 10) + 1)
    )


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())
