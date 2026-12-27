"""Stops an agent that runs away: one that uses too much in a day, or repeats itself.

It counts tokens, not money, because prices change and differ for each deal. Text that a provider
kept from the last request costs about a tenth, so it counts as a tenth.
"""

import json
import threading
from collections.abc import Iterator
from contextlib import suppress
from datetime import date
from hashlib import sha256
from itertools import takewhile
from pathlib import Path
from typing import Any

FILE = "spending.json"
KEPT_COSTS = 0.1
_lock = threading.Lock()


def _today(home: Path) -> dict:
    day = date.today().isoformat()
    try:
        found = json.loads((home / FILE).read_text("utf-8"))
        if found["day"] == day and isinstance(found["used"], dict):
            return found
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"day": day, "used": {}, "told": []}


def _save(home: Path, found: dict) -> None:
    (home / FILE).write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")


def used(home: Path, who: str = "") -> int:
    """Tokens since midnight, for one app or agent, or for all of them."""
    counts = _today(home)["used"]
    return counts.get(who, 0) if who else sum(counts.values())


def add(home: Path, who: str, tokens: int) -> None:
    with _lock:
        found = _today(home)
        found["used"][who] = found["used"].get(who, 0) + tokens
        _save(home, found)


class Under:
    """Counts what is still being answered, so that 50 requests at once can't slip past a limit."""

    def __init__(self):
        self.lock, self.open = threading.Lock(), {}

    def enter(self, home: Path, who: str, body: dict, most: int | None) -> int | None:
        """What was set aside for this request, or None if there isn't enough left."""
        wrote = body.get("max_tokens") or body.get("max_completion_tokens")
        wrote = wrote or body.get("max_output_tokens") or 0
        # A tenth, because most replies are far shorter than the most they may be.
        guess = (
            len(json.dumps(body, ensure_ascii=False)) // 40
            + min(_number({"n": wrote}, "n"), 10_000) // 10
        )
        with self.lock:
            if most and used(home, who) + self.open.get(who, 0) >= most:
                return None
            self.open[who] = self.open.get(who, 0) + guess
        return guess

    def leave(self, who: str, guess: int) -> None:
        with self.lock:
            self.open[who] = max(0, self.open.get(who, 0) - guess)


def first_time(home: Path, who: str) -> bool:
    """A stuck agent asks again and again. One line in the log for each day is enough."""
    with _lock:
        found = _today(home)
        if who in found.setdefault("told", []):
            return False
        found["told"].append(who)
        _save(home, found)
    return True


class Meter:
    """Reads what a reply cost, from the whole reply or from its events."""

    def __init__(self, asked: Any):
        self.asked, self.written, self.seen = asked, 0, {}

    def feed(self, data: Any) -> None:
        if not isinstance(data, dict):
            return
        self.written += 1
        for part in (data, data.get("message"), data.get("response")):
            if isinstance(part, dict) and isinstance(part.get("usage"), dict):
                self.seen |= {k: v for k, v in part["usage"].items() if v}

    @property
    def tokens(self) -> int:
        found = self.seen
        if not found:  # some streams don't say, so this is a guess: four letters to a token
            return len(json.dumps(self.asked, ensure_ascii=False)) // 4 + self.written
        read = _number(found, "input_tokens") or _number(found, "prompt_tokens")
        wrote = _number(found, "output_tokens") or _number(found, "completion_tokens")
        # Anthropic counts kept text apart. OpenAI counts it as part of the input.
        details = found.get("input_tokens_details") or found.get("prompt_tokens_details") or {}
        inside = min(_number(details, "cached_tokens"), read)
        apart = _number(found, "cache_read_input_tokens")
        new = read - inside + _number(found, "cache_creation_input_tokens")
        return round(new + wrote + (inside + apart) * KEPT_COSTS)


def _number(found: Any, key: str) -> int:
    value = found.get(key) if isinstance(found, dict) else 0
    return value if isinstance(value, int) and value > 0 else 0


def step(name: str, arguments: Any) -> str:
    """The same for two calls that do the same thing."""
    if isinstance(arguments, str):
        with suppress(ValueError):
            arguments = json.loads(arguments)
    text = json.dumps([name, arguments], sort_keys=True, ensure_ascii=False)
    return sha256(text.encode("utf-8", "replace")).hexdigest()


def stuck_on(body: dict, limit: int) -> str:
    """The step an agent just took `limit` times in a row, with the same result each time."""
    done = [(step(name, given), result) for name, given, result, _ in steps(body)]
    if len(done) < limit:
        return ""
    again = sum(1 for _ in takewhile(lambda one: one == done[-1], reversed(done)))
    return done[-1][0] if again >= limit else ""


def steps(body: dict) -> Iterator[tuple[str, Any, str, bool]]:
    """Each finished call, its result and whether it failed, in any of the three formats."""
    calls: dict[Any, tuple[str, Any]] = {}
    items = body.get("messages") or body.get("input")
    for item in items if isinstance(items, list) else ():
        content = item.get("content")
        blocks = content if isinstance(content, list) else []
        for part in (item, *(item.get("tool_calls") or ()), *blocks):
            if not isinstance(part, dict):
                continue
            kind, inner = part.get("type") or "", part.get("function") or part
            if kind in ("function", "tool_use") or kind.endswith("_call"):
                keys = ("arguments", "input", "action", "operation")
                given = next((inner[k] for k in keys if k in inner), None)
                calls[part.get("call_id") or part.get("id")] = str(inner.get("name") or kind), given
            answers = part.get("tool_use_id") or part.get("tool_call_id")
            answers = answers or (part.get("call_id") if kind.endswith("_output") else None)
            if answers in calls:
                result = part.get("content", part.get("output"))
                text = json.dumps(result, sort_keys=True, ensure_ascii=False)
                yield *calls[answers], text, part.get("is_error") is True
