"""Cursor: a hook in this folder makes it ask Kavach before each step."""

import os
import re
import shutil
import sys
from pathlib import Path

from ..files import read_json, save_json
from .notes import keep_here, save_or_remove

HOOKS = Path(".cursor/hooks.json")
_ASK = "kavach/cursor.py"


def versions() -> list[int]:
    """The main version of each Cursor on this computer. 0 is one that doesn't say."""
    places = [
        Path("/Applications/Cursor.app/Contents/Resources/app"),
        Path.home() / "Applications/Cursor.app/Contents/Resources/app",
        Path("/usr/share/cursor/resources/app"),
        Path("/opt/Cursor/resources/app"),
    ]
    for name in ("LOCALAPPDATA", "ProgramFiles"):
        if base := os.environ.get(name):
            inner = "Programs/cursor" if name == "LOCALAPPDATA" else "cursor"
            places.append(Path(base) / inner / "resources/app")
    found = []
    if program := shutil.which("cursor"):
        places.append(Path(program).resolve().parent.parent)
    for place in {p for p in places if p.is_dir()}:
        major = re.match(r"\d+", str(read_json(place / "package.json").get("version", "")))
        found.append(int(major[0]) if major else 0)
    return found or ([0] if program else [])


def _asks() -> dict:
    # PowerShell only starts a quoted program after an &.
    call = "& " if os.name == "nt" else ""
    python, asks = sys.executable, Path(__file__).parents[1] / "cursor.py"
    # -I and -S skip what this small file doesn't need, so each step waits less.
    command = f'{call}"{python}" -I -S "{asks}"'.replace("\\", "/")
    return {"command": command, "timeout": 290, "failClosed": True}


def _steps(found: list[int]) -> dict[str, dict]:
    """The moments Cursor asks at. An older Cursor drops the whole file for one it doesn't know."""
    steps = {n: _asks() for n in ("beforeShellExecution", "beforeMCPExecution", "beforeReadFile")}
    if found and min(found) >= 3:
        edits = "Write|StrReplace|EditNotebook|ApplyPatch|Delete"
        steps["preToolUse"] = {**_asks(), "matcher": f"^({edits})$"}
        steps["postToolUse"] = {**_asks(), "matcher": "^MCP:", "failClosed": False}
    return steps


def _without_asking(hooks: dict) -> dict:
    left = {
        name: [h for h in listed if _ASK not in str(h.get("command", ""))]
        for name, listed in hooks.items()
    }
    return {name: listed for name, listed in left.items() if listed}


def readable(folder: Path) -> bool:
    file = folder / HOOKS
    if not file.exists():
        return True
    hooks = read_json(file).get("hooks")
    return isinstance(hooks, dict) and all(
        isinstance(listed, list) and all(isinstance(h, dict) for h in listed)
        for listed in hooks.values()
    )


def is_on(folder: Path) -> bool:
    if not readable(folder):
        return False
    hooks = read_json(folder / HOOKS).get("hooks", {})
    return any(_ASK in str(h.get("command", "")) for h in hooks.get("beforeShellExecution", []))


def on(folder: Path) -> None:
    before = read_json(folder / HOOKS)
    hooks = _without_asking(before.get("hooks", {}))
    for name, ours in _steps(versions()).items():
        hooks[name] = [ours, *hooks.get(name, [])]  # the old Cursor stops at the first answer
    save_json(folder / HOOKS, {"version": 1, **before, "hooks": hooks})
    keep_here(folder, HOOKS)


def off(folder: Path) -> bool:
    if not is_on(folder):
        return False
    before = read_json(folder / HOOKS)
    hooks = _without_asking(before["hooks"])
    save_or_remove(folder / HOOKS, {**before, "hooks": hooks} if hooks else {})
    return True
