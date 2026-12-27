"""Decides whether an agent may make a tool call, and which personal data the tool may see."""

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from .pii import Vault

Decision = Literal["allow", "ask", "deny"]
Kind = Literal["aadhaar", "pan", "phone", "email", "card", "ssn", "iban", "otp", "secret"]


class ToolRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Decision = "allow"
    yours: list[str] = []  # arguments that must be the person who is asking, such as account_id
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
    given: tuple[str, ...] = ()  # arguments the user is known to have supplied
    by_you: bool = False  # a person answered
    seconds: float = 0  # how long they took
    # What else a person should see before they answer. It is never logged.
    shows: dict[str, str] = field(default_factory=dict, compare=False)


def name_and_arguments(call: dict) -> tuple[str, str]:
    inner = call.get("function") or call.get("custom") or {}
    text = inner.get("arguments", inner.get("input"))
    return str(inner.get("name") or ""), text if isinstance(text, str) else json.dumps(text)


def judge(tools: Tools, call: dict, trusted: str, user: str = "") -> Judged:
    """`trusted` is what the user and the developer wrote. Tool results are never part of it."""
    name, text = name_and_arguments(call)
    rule = tools.rule_for(name)
    listed = any(fnmatchcase(name, pattern) for pattern in tools.rules)
    if rule.action != "allow":
        reason = {
            ("ask", True): "This tool needs a person's approval.",
            ("ask", False): "No rule covers this tool, so a person decides.",
            ("deny", True): "This tool is not allowed.",
            ("deny", False): "No rule covers this tool, so it is refused.",
        }[rule.action, listed]
        return Judged(name, rule.action, reason)
    if rule.from_user or rule.yours:
        try:
            arguments = json.loads(text or "{}")
        except json.JSONDecodeError:
            arguments = None
        if not isinstance(arguments, dict):
            unread = "deny" if rule.yours else "ask"
            return Judged(name, unread, "Its arguments can't be read.")
        for argument in rule.yours:
            if not user:
                return Judged(name, "deny", "The app didn't say who is asking.")
            wanted = list(_values(arguments.get(argument)))
            if not wanted or any(value != user for value in wanted):
                return Judged(name, "deny", f'"{argument}" belongs to somebody else.')
        for argument in rule.from_user:
            if not all(_written_in(v, trusted) for v in _values(arguments.get(argument))):
                return Judged(name, "ask", f'The user never typed what is in "{argument}".')
    return Judged(name, "allow", "", tuple(rule.personal_data), (*rule.from_user, *rule.yours))


def fill(call: dict, judged: Judged, vault: Vault) -> dict:
    """Puts personal data back where the user pointed it or a rule trusts the tool with it."""
    key = "function" if "function" in call else "custom"
    field = "arguments" if key == "function" else "input"
    text = name_and_arguments(call)[1]
    try:
        arguments = json.loads(text)
    except json.JSONDecodeError:
        arguments = None
    if isinstance(arguments, dict):
        filled = {
            name: map_strings(
                value,
                lambda text, n=name: vault.restore(
                    text, None if n in judged.given else judged.personal_data
                ),
            )
            for name, value in arguments.items()
        }
        text = json.dumps(filled, ensure_ascii=False)
    else:
        text = vault.restore(text, judged.personal_data)
    return {**call, key: {**call[key], field: text}}


def map_strings(value: Any, change: Callable[[str], str]) -> Any:
    if isinstance(value, str):
        return change(value)
    if isinstance(value, list):
        return [map_strings(inner, change) for inner in value]
    if isinstance(value, dict):
        return {name: map_strings(inner, change) for name, inner in value.items()}
    return value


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
