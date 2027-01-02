"""Claude Code: its settings for this folder send it through Kavach."""

import os
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import quote

from .. import launch
from ..files import read_json, save_json
from ..keys import Keys
from .notes import keep_here, save_or_remove

SETTINGS = Path(".claude/settings.local.json")
_UP = "-m kavach up"


def ours(address: object) -> bool:
    return isinstance(address, str) and launch.ours(address)


def _hook() -> dict:
    python = sys.executable.replace("\\", "/")
    return {"type": "command", "command": f'"{python}" -P {_UP}', "timeout": 100}


def _without_hook(hooks: dict) -> dict:
    kept = []
    for group in hooks.get("SessionStart", []):
        left = [h for h in group.get("hooks", []) if _UP not in str(h.get("command", ""))]
        if left:
            kept.append({**group, "hooks": left})
    rest = {name: value for name, value in hooks.items() if name != "SessionStart"}
    return {**rest, "SessionStart": kept} if kept else rest


def readable(file: Path) -> bool:
    """A file with a mistake or a comment in it is someone's work, so it's never written over."""
    if not file.exists():
        return True
    found = read_json(file)
    return bool(found) and all(isinstance(found.get(k, {}), dict) for k in ("env", "hooks"))


def is_on(folder: Path) -> bool:
    env = read_json(folder / SETTINGS).get("env")
    return isinstance(env, dict) and ours(env.get("ANTHROPIC_BASE_URL"))


def goes_to(folder: Path) -> str:
    """Where someone already sends Claude Code, such as their company's own proxy."""
    places = [folder / SETTINGS, folder / ".claude/settings.json"]
    places.append(Path.home() / ".claude/settings.json")
    found = [read_json(place).get("env") for place in places]
    found.append(dict(os.environ))
    addresses = [env.get("ANTHROPIC_BASE_URL") for env in found if isinstance(env, dict)]
    return next((str(a) for a in addresses if a), "")


def on(folder: Path) -> None:
    off(folder)
    settings = read_json(folder / SETTINGS)
    headers = f"x-kavach-project: {quote(str(folder), safe='/: ')}"
    if own := settings.get("env", {}).get("ANTHROPIC_CUSTOM_HEADERS"):
        headers = f"{own}\n{headers}"
    keys = Keys(launch.HOME / "keys.json")
    if keys.all():  # once there is one key, every request needs one
        headers += f"\nx-kavach-key: {keys.add(f'{folder.name} {secrets.token_hex(3)}')}"
    env = {"ANTHROPIC_BASE_URL": launch.ADDRESS, "ANTHROPIC_CUSTOM_HEADERS": headers}
    settings["env"] = {**settings.get("env", {}), **env}
    hooks = _without_hook(settings.get("hooks", {}))
    hooks["SessionStart"] = [*hooks.get("SessionStart", []), {"hooks": [_hook()]}]
    settings["hooks"] = hooks
    save_json(folder / SETTINGS, settings)
    keep_here(folder, SETTINGS)


def off(folder: Path) -> bool:
    file = folder / SETTINGS
    settings = read_json(file)
    if not is_on(folder):
        return False
    env = settings["env"]
    del env["ANTHROPIC_BASE_URL"]
    headers = env.pop("ANTHROPIC_CUSTOM_HEADERS", "")
    if key := re.search(r"x-kavach-key: (\S+)", headers):
        keys = Keys(launch.HOME / "keys.json")
        if name := keys.owner(key[1]):
            keys.remove(name)
    own = [line for line in headers.splitlines() if not line.startswith("x-kavach-")]
    if own:
        env["ANTHROPIC_CUSTOM_HEADERS"] = "\n".join(own)
    settings["hooks"] = _without_hook(settings.get("hooks", {}))
    settings = {k: value for k, value in settings.items() if value or k not in ("env", "hooks")}
    save_or_remove(file, settings)
    return True
