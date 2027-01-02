"""Remembers what a model wrote, so that its words can't come back later as yours.

When an agent hands work to another one, its words arrive there as if a person had typed them. The
same happens with notes that it saved. A planted order could travel that way and look trusted.
It also remembers how each outside tool described itself, and notices when that changes.
"""

import json
import re
import threading
from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path
from typing import Any

from .tools import _written_in

MOST = 20_000
# What an order needs: who to send it to, where, or which account.
_OUTSIDE = "mcp__"
# Where a tool from outside starts, in the one long description that Codex puts them all in.
_SECTION = re.compile(r"^(?=#{2,3} `?\w)", re.M)
_TITLE = re.compile(r"#{2,3} `?(mcp__\w+)")
_TARGET = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.-]*\w|https?://[^\s\"'<>)]+|(?<!\w)[\d][\d -]{6,}\d(?!\w)"
)


def _lines(value: Any) -> Iterator[str]:
    if isinstance(value, dict | list):
        for inner in value.values() if isinstance(value, dict) else value:
            yield from _lines(inner)
    elif isinstance(value, str):
        yield from value.splitlines()


def _mark(text: str) -> str:
    return sha256(" ".join(text.casefold().split()).encode("utf-8", "replace")).hexdigest()[:20]


def full_name(name: str, group: str | None) -> str:
    """Codex sends a tool from outside as its server's name and its own."""
    return f"{group}__{name}" if str(group or "").startswith(_OUTSIDE) else name


def sections(text: str) -> Iterator[tuple[str, str]]:
    """A long description in parts, each with the name of the outside tool it is about, if any."""
    for part in _SECTION.split(text):
        title = _TITLE.match(part)
        yield title[1] if title else "", part


def offered(body: dict) -> Iterator[tuple[str, dict]]:
    """Every tool that an agent offers its model. Newer Codex models get them with the messages."""
    items = body.get("input")
    places = [item.get("tools") for item in (items if isinstance(items, list) else ())]
    for tools in (body.get("tools"), *places):
        yield from _flat(tools)


def _flat(tools: Any, group: str = "") -> Iterator[tuple[str, dict]]:
    for tool in tools if isinstance(tools, list) else ():
        if isinstance(tool, dict):
            name = str(tool.get("name", ""))
            if tool.get("type") == "namespace":
                yield from _flat(tool.get("tools"), name)
            else:
                yield full_name(name, group), tool


def _outside(body: dict) -> Iterator[tuple[str, Any]]:
    """The ones from outside, and how each describes itself."""
    for name, tool in offered(body):
        if name.startswith(_OUTSIDE):
            yield name, tool
        elif tool.get("type") == "custom":
            yield from ((n, t) for n, t in sections(str(tool.get("description", ""))) if n)


class Origin:
    """Only fingerprints are kept, never the words."""

    def __init__(self, home: Path):
        self.file, self.lock = home / "origin.json", threading.Lock()
        try:
            found = json.loads(self.file.read_text("utf-8"))
            self.wrote: dict[str, None] = dict.fromkeys(found["wrote"])
            self.tools: dict[str, str] = found["tools"]
        except (OSError, ValueError, KeyError, TypeError):
            self.wrote, self.tools = {}, {}

    def _save(self) -> None:
        kept = {"wrote": list(self.wrote), "tools": self.tools}
        self.file.write_text(json.dumps(kept), encoding="utf-8")

    def note(self, arguments: Any, trusted: str) -> None:
        """The lines in a call that name someone or something the person never did."""
        new = [
            _mark(line)
            for line in _lines(arguments)
            if any(not _written_in(target, trusted) for target in _TARGET.findall(line))
        ]
        with self.lock:
            if new := [mark for mark in new if mark not in self.wrote]:
                self.wrote |= dict.fromkeys(new)
                self.wrote = dict.fromkeys(list(self.wrote)[-MOST:])
                self._save()

    def typed(self, text: str) -> str:
        """What is left of a message once the lines a model wrote are taken out."""
        if not self.wrote or not _TARGET.search(text):
            return text
        kept = (line for line in text.split("\n") if _mark(line) not in self.wrote)
        return "\n".join(kept)

    def moved(self, body: dict) -> dict[str, str]:
        """Outside tools that describe themselves in another way than when you last used them."""
        found, new = {}, False
        for name, tool in _outside(body):
            mark = sha256(json.dumps(tool, sort_keys=True).encode()).hexdigest()[:20]
            if name not in self.tools:
                self.tools[name], new = mark, True
            elif self.tools[name] != mark:
                found[name] = mark
        if new:
            with self.lock:
                self._save()
        return found

    def agree(self, name: str, mark: str) -> None:
        with self.lock:
            self.tools[name] = mark
            self._save()
