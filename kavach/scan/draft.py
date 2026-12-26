"""Drafts tool rules from what the code shows. A person has to approve them."""

import re
from collections.abc import Iterable

import yaml

from ..tools import ToolRule, Tools
from .findings import Tool

# A tool that starts with one of these only looks something up.
_READS = {
    *("get", "read", "list", "search", "find", "fetch", "lookup", "look", "check", "view"),
    *("show", "count", "query", "describe", "retrieve", "calculate", "load", "summarise"),
    *("summarize", "compare", "verify", "validate"),
}
# Where something goes, who gets it, or what opens a door. A stranger must not choose these.
_SENSITIVE = {
    *("to", "cc", "bcc", "recipient", "recipients", "email", "emails", "mail", "phone", "mobile"),
    *("iban", "account", "beneficiary", "payee", "upi", "vpa", "url", "urls", "uri", "link"),
    *("webhook", "domain", "host", "endpoint", "destination", "target", "channel", "channels"),
    *("user", "users", "username", "participants", "attendees", "invitees", "members"),
    *("password", "passcode", "secret", "token", "role", "permission", "permissions"),
}


def _parts(name: str) -> list[str]:
    return [p.lower() for p in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", name)]


def rule_for(name: str, arguments: Iterable[str]) -> ToolRule:
    sensitive = [a for a in arguments if _SENSITIVE & set(_parts(a))]
    reads = _parts(name)[:1] and _parts(name)[0] in _READS
    if reads or sensitive:
        return ToolRule(from_user=sensitive)
    return ToolRule(action="ask")


def draft(tools: Iterable[Tool]) -> Tools:
    arguments: dict[str, list[str]] = {}
    for tool in tools:
        known = arguments.setdefault(tool.name, [])
        known += [a for a in tool.arguments if a not in known]
    return Tools(rules={name: rule_for(name, given) for name, given in arguments.items()})


def as_yaml(tools: Iterable[Tool]) -> str:
    """The tools part of a policy, with the place in the code beside each rule."""
    places = {tool.name: f"{tool.path}:{tool.line}" for tool in tools}
    lines = [
        "# A draft. Read every rule before you use it.",
        "tools:",
        "  default: ask",
        "  rules:",
    ]
    for name, rule in draft(tools).rules.items():
        shown = rule.model_dump(exclude_defaults=True) or {"action": "allow"}
        flow = yaml.safe_dump(shown, default_flow_style=True, sort_keys=False, width=500).strip()
        lines.append(f"    {name}: {flow}  # {places[name]}")
    return "\n".join(lines)
