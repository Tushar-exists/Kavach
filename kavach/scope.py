"""One yes for a whole task, so that nobody has to answer the same question ten times.

A yes covers what is written on the button and nothing else. Steps that destroy something, or that
reach for Kavach itself, are asked about each time.
"""

import json
import re
from typing import Any
from urllib.parse import urlsplit

from .commands import REASONS
from .tools import Judged

HOUR = 3600
OUTSIDE = "It changes a file outside your project."
KEYS = "It opens a file with keys or passwords, and Cursor would send them to the model."
ORDERS = "The file holds orders for the agent that you may not have written."
_ARGUMENT = re.compile(r'^The user never typed what is in "(.+)"\.$')
_CHAINED = re.compile(r"[;&|`\n<>]|\$\(")
_LINK = re.compile(r"https?://[^\s\"'<>]+")
_PLAIN_FLAGS = set("-s -S -sS -f -i -X --request -d --data --json --data-raw --silent".split())
_SHELLS = re.compile(
    r"^(?:bash|shell|powershell|exec|exec_command|local_shell\w*|shell_command)$", re.I
)


def _one_place(command: Any) -> str:
    """The only server a plain curl command talks to. Anything less plain is asked each time."""
    links = _LINK.findall(command) if isinstance(command, str) else []
    if len(links) != 1 or _CHAINED.search(command) or "@" in command:
        return ""
    words = command.replace(links[0], " ").split()
    plain = all(word in _PLAIN_FLAGS for word in words if word.startswith("-"))
    # curl also takes an address without https:// before it.
    if words[:1] != ["curl"] or not plain or re.search(r"\w[.:]\w", " ".join(words)):
        return ""
    try:
        return urlsplit(links[0]).hostname or ""
    except ValueError:
        return ""


def covers(judged: Judged, arguments: Any) -> tuple[str, str] | None:
    """A key that two calls share if one yes may cover both, and what that yes means."""
    reason = judged.reason
    given = arguments if isinstance(arguments, dict) else {}
    if reason == OUTSIDE:
        place = next((str(v) for k, v in given.items() if re.search(r"path|file", k, re.I)), "")
        folder = re.split(r"[\\/][^\\/]*$", place)[0]
        return (f"edit {folder}", f"changes in {folder}") if folder and ".." not in place else None
    if reason in (KEYS, ORDERS):  # an editor opens the same file many times
        place = str(given.get("file_path", ""))
        return (f"{reason} {place}", f"opening {place}") if place else None
    if argument := _ARGUMENT.match(reason):
        value = json.dumps(given.get(argument[1]), ensure_ascii=False)
        said = value.strip('"[]')
        return f"{judged.name} {argument[1]} {value}", f"{judged.name} to {said}"[:120]
    if reason == REASONS["send"]:
        host = _one_place(given.get("command"))
        return (f"send {host}", f"curl to {host}") if host else None
    if reason == "This tool needs a person's approval." and not _SHELLS.match(judged.name):
        return f"tool {judged.name}", f"every use of {judged.name}"
    return None
