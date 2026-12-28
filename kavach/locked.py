"""Keeps the real model key out of the project, so that nothing can spend around Kavach.

An agent that hit its limit once wrote its own script with the key from .env, and spent $453 in a
day. After `kavach lock` that file holds a stand-in, which works only through Kavach.
"""

import json
import os
import re
import secrets
from pathlib import Path

from .apps import slug
from .keys import PREFIX

FILES = (".env", ".env.local")
PROVIDERS = {"OPENAI_API_KEY": "openai", "ANTHROPIC_API_KEY": "anthropic"}
_LINE = re.compile(
    rf"^(\s*(?:export\s+)?({'|'.join(PROVIDERS)})\s*=\s*)([\"']?)([^\s\"'#]+)\3", re.M
)


def _load(home: Path) -> dict[str, dict]:
    try:
        return json.loads((home / "locked.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _save(home: Path, found: dict) -> None:
    home.mkdir(parents=True, exist_ok=True)
    file = home / "locked.json"
    file.touch(mode=0o600)
    file.write_text(json.dumps(found, indent=1), encoding="utf-8")


def _read(file: Path) -> str:
    with file.open(encoding="utf-8", newline="") as opened:  # its line ends stay as they are
        return opened.read()


def _write(file: Path, text: str) -> None:
    with file.open("w", encoding="utf-8", newline="") as opened:
        opened.write(text)


def loose(folder: Path) -> list[str]:
    """Files in which a real key is within reach of any script."""
    return [
        name
        for name in FILES
        if (folder / name).is_file()
        and any(not m[4].startswith(PREFIX) for m in _LINE.finditer(_read(folder / name)))
    ]


def lock(home: Path, folder: Path) -> list[str]:
    found, done = _load(home), []
    for name in loose(folder):

        def swap(hit: re.Match) -> str:
            if hit[4].startswith(PREFIX):
                return hit[0]
            stand_in = PREFIX + secrets.token_urlsafe(24)
            found[stand_in] = {
                "app": slug(folder.name),
                "provider": PROVIDERS[hit[2]],
                "key": hit[4],
            }
            return f"{hit[1]}{hit[3]}{stand_in}{hit[3]}"

        text = _LINE.sub(swap, _read(folder / name))
        _save(home, found)  # first, so that a key is never in neither place
        _write(folder / name, text)
        done.append(name)
    return done


def unlock(home: Path, folder: Path) -> list[str]:
    found, done, used = _load(home), [], set()
    for name in FILES:
        if not (folder / name).is_file():
            continue
        before = _read(folder / name)

        def swap(hit: re.Match) -> str:
            if hit[4] not in found:
                return hit[0]
            used.add(hit[4])
            return f"{hit[1]}{hit[3]}{found[hit[4]]['key']}{hit[3]}"

        after = _LINE.sub(swap, before)
        if after != before:
            _write(folder / name, after)
            done.append(name)
    if used:
        _save(home, {k: v for k, v in found.items() if k not in used})
    return done


def still_locked(home: Path) -> list[str]:
    """The apps whose real key is only here."""
    return sorted({kept["app"] for kept in _load(home).values()})


def real(home: Path, given: str, app: str, provider: str) -> str:
    """The key behind a stand-in, only for the app and the provider it was made for."""
    kept = _load(home).get(given, {})
    fits = kept.get("app") == app and kept.get("provider") == provider
    return kept["key"] if fits else ""


def main(args) -> int:
    from .launch import HOME

    folder = Path(os.getcwd())
    if args.back:
        done = unlock(HOME, folder)
        print(f"Your own key is back in {', '.join(done)}." if done else "Nothing was locked here.")
        return 0
    done = lock(HOME, folder)
    if not done:
        print("There's no OpenAI or Anthropic key in .env or .env.local here.")
        return 0
    print(f"Moved your key out of {', '.join(done)} and into {HOME}.")
    print("A stand-in is in its place. It works only when you start your app with: kavach run")
    print("To undo this: kavach unlock")
    return 0
