"""Notices when a provider starts answering with another model than before.

"gpt-5" can mean a new model tomorrow, without a word. Every reply names the model that wrote it,
so the first reply from a new one is the moment to test again. A provider that changes a model and
keeps its name can't be noticed here, which is why an old test asks to be run again too.
"""

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

FILE = "models.json"
_lock = threading.Lock()


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _load(home: Path) -> dict:
    try:
        found = json.loads((home / FILE).read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def named_in(data: object) -> str:
    """The model that a reply, or the start of a streamed one, says it came from."""
    if not isinstance(data, dict):
        return ""
    for part in (data, data.get("message"), data.get("response")):
        if isinstance(part, dict) and isinstance(part.get("model"), str):
            return part["model"]
    return ""


def notice(home: Path, who: str, asked: str, answered: str) -> str:
    """Returns the model that used to answer, if this one is new."""
    if not answered:
        return ""
    with _lock:
        everyone = _load(home)
        seen = everyone.setdefault(who, {}).setdefault(asked, {})
        if answered in seen:
            return ""
        before = next(reversed(seen), "")
        seen[answered] = now()
        text = json.dumps(everyone, ensure_ascii=False, indent=1)
        (home / FILE).write_text(text, encoding="utf-8")
    return before


def since(home: Path, who: str, when: str) -> list[str]:
    """What changed at or after a time, in words."""
    found = []
    for asked, seen in _load(home).get(who, {}).items():
        names = list(seen)
        for old, new in zip(names, names[1:], strict=False):
            if seen[new] >= when:
                found.append(f"{asked} is now answered by {new}, and was by {old}")
    return found
