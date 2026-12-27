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

    def moved(self, tools: Any) -> dict[str, str]:
        """Outside tools that describe themselves in another way than when you last used them."""
        found, new = {}, False
        for tool in tools if isinstance(tools, list) else ():
            name = str(tool.get("name", "")) if isinstance(tool, dict) else ""
            if not name.startswith("mcp__"):
                continue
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
