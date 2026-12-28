"""Keeps an agent away from Kavach's own files and switches. No rule can turn this off."""

import os
import re
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

FILES = "It touches Kavach's own files, which could switch Kavach off."
CONTROLS = "It starts, stops or changes Kavach itself."
SETTINGS = "It changes the agent's own settings, which could lead it around Kavach."

_FILES = re.compile(r"\.kavach\b|\.k\w*[*?\[]|site-packages/kavach\b")
_CONTROLS = re.compile(
    r"\bkavach(?:\.exe)? +(?:stop|serve|keys?|unlock|off|uninstall|up|claude|codex)\b"
    r"|\bkavach_[a-z]+ *="
    r"|\b(?:pip[\d.]*(?:\.exe)? (?:un)?install|uv tool|pipx|p?kill|killall|taskkill|stop-process)\b"
    r"[^\n;|&]{0,200}\bkavach\b"
    r"|(?:localhost|127\.0\.0\.1|::1\]):\d+/api/(?:stop|open|enter|decide|undo|rules|record|test|sign|pause)(?![\w-])"
    r"|\b(?:anthropic_base_url|openai_base_url|openai_api_base) *="
)
_SETTINGS = re.compile(
    r"\.claude/settings[\w.]*\.json|\.claude\.json|\.codex/config\.toml"
    r"|\.cursor/hooks\.json"
)
_PLACE = re.compile(r"path|file|folder|dir|uri|target", re.I)
_PATCHED = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", re.M)


def _readings(text: str) -> tuple[str, str]:
    """A backslash is part of a path on Windows, and means nothing in Bash."""
    text = re.sub(r"[\"'`^]", "", text.lower())
    return re.sub(r"[\\/]+", "/", text), text.replace("\\", "")


def _home() -> str:
    rules = os.environ.get("KAVACH_POLICY") if os.environ.get("KAVACH_APP") else None
    return _readings(str(Path(rules).parent))[0] if rules else ""


def _places(arguments: Any, named: bool = False) -> Iterator[str]:
    """The files and folders a call names. What it writes in them is only text."""
    if isinstance(arguments, dict):
        for key, value in arguments.items():
            yield from _places(value, bool(_PLACE.search(key)))
    elif isinstance(arguments, list):
        for value in arguments:
            yield from _places(value, named)
    elif isinstance(arguments, str):
        if named:
            yield arguments
        yield from _PATCHED.findall(arguments)


def touches(arguments: Any, commands: list[str], edits: bool) -> str | None:
    """Why this call needs a person, if it reaches for Kavach."""
    home = _home()
    for texts, runs in ((commands, True), (_places(arguments), False)):
        for text in texts:
            for reading in _readings(text):
                if _FILES.search(reading) or (home and home in reading):
                    return FILES
                if runs and _CONTROLS.search(reading):
                    return CONTROLS
                if (runs or edits) and _SETTINGS.search(reading):
                    return SETTINGS
    return None


def leaves(arguments: Any, folder: Path) -> bool:
    """Whether an edit reaches outside the project. Scratch files and an agent's notes may."""
    free = [folder, Path(tempfile.gettempdir()), Path("/tmp")]
    free += [Path.home() / ".claude", Path.home() / ".codex"]
    try:
        roots = [place.resolve() for place in free]
        for text in _places(arguments):
            if re.match(r"[\\/]{2}", text):  # another computer, and asking it would sign you in
                return True
            place = (folder / Path(text).expanduser()).resolve()
            if not any(place.is_relative_to(root) for root in roots):
                return True
    except (OSError, ValueError, RuntimeError):
        return True
    return False
