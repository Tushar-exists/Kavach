"""Looks one step further: at the script that a command runs, and the database it points at.

`npm run reset` says nothing by itself. What it does stands in package.json, and which database it
hits stands in .env. Both are on this computer, so Kavach reads them before it lets the command go.
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

from .commands import Risk, risk
from .shell import SHELLS, programs_in, unquoted, with_values, without_text

_MOST = 200_000  # characters in a script
_MANAGERS = {"npm", "pnpm", "yarn", "bun"}
_DIRECT = {"test", "start", "stop", "restart"}  # npm runs these without the word "run"
_ADDRESS = re.compile(r"^(?:export +)?([A-Z][A-Z0-9_]*)\s*=\s*[\"']?(\w[\w+.-]*://[^\s\"']+)", re.M)
_FURTHER = re.compile(
    r"(?:^|[\s\"'=])(?:~|/(?!dev/null)|\.\.|\$|%\w|[A-Za-z]:[\\/]|\*|\.(?:\s|$|/\*))", re.M
)
_USUAL = re.compile(r"(?:DATABASE|POSTGRES\w*|MYSQL|MONGO\w*|REDIS|DB)_(?:URL|URI|DSN)$")


def _read(folder: Path, name: str) -> str:
    """Only files in the project. A network path would sign you in somewhere."""
    if re.match(r"[\\/]{2}", name) or re.match(r"[\\/]{2}", str(folder)):
        return ""
    try:
        file = (folder / name).resolve()
        if not file.is_relative_to(folder.resolve()) or not file.is_file():
            return ""
        if file.stat().st_size > _MOST:
            return ""
        text = file.read_text("utf-8", errors="replace")
    except (OSError, ValueError):
        return ""
    return "" if "\0" in text else text


def _behind(command: str, folder: Path) -> Iterator[tuple[str, str, Path]]:
    """The name and text of each script this command runs, and the folder it runs in."""
    text, _ = without_text(with_values(command))
    here = folder
    for part, _fed in programs_in(text):
        program, words = part.program, [unquoted(word) for word in part.rest]
        names = [word for word in words if word[:1] != "-"]
        if program == "cd" and names:
            here = here / names[0]
        elif program in _MANAGERS and names:
            wanted = names[1:2] if names[0] in ("run", "run-script") else names[:1]
            if program == "npm" and names[0] not in ("run", "run-script", *_DIRECT):
                continue
            try:
                scripts = json.loads(_read(here, "package.json"))["scripts"]
                found = [(n, scripts.get(n)) for w in wanted for n in (f"pre{w}", w, f"post{w}")]
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
            for name, line in found:
                if isinstance(line, str):
                    yield f"{name} in package.json", line, here
        elif program == "make":
            makefile = _read(here, "Makefile") or _read(here, "makefile")
            for name, recipe in _recipes(makefile, names):
                yield f"{name} in Makefile", recipe, here
        else:
            first = unquoted(part.said[0]) if part.said else ""
            script = names[0] if program in SHELLS | {"source", "."} and names else first
            runs = script != first or script.endswith((".sh", ".bash", ".ps1", ".cmd", ".bat"))
            if runs and (text := _read(here, script)):
                yield script, text, here


def opened(command: str, folder: Path, depth: int = 0) -> dict[str, str]:
    """The scripts that a command runs, and the ones they run, to show beside it."""
    found: dict[str, str] = {}
    for name, text, here in _behind(command, folder) if depth < 3 else ():
        found[name] = text[:4000]
        found = opened(text, here, depth + 1) | found
    return dict(list(found.items())[:8])


def _recipes(makefile: str, wanted: list[str]) -> Iterator[tuple[str, str]]:
    rules: dict[str, tuple[list[str], list[str]]] = {}
    lines: list[str] = []
    for line in makefile.splitlines():
        if line.startswith("\t"):
            lines.append(line.strip().lstrip("@-+"))
        elif rule := re.match(r"([\w./ -]+):(?!=)([^=#]*)", line):
            lines = []
            for name in rule[1].split():
                rules[name] = (rule[2].split(), lines)
    waiting, done = wanted or list(rules)[:1], set()
    while waiting:
        name = waiting.pop(0)
        if name in rules and name not in done:
            done.add(name)
            needs, recipe = rules[name]
            waiting += needs
            yield name, "\n".join(recipe)


def behind(
    command: str, asked: list[Risk], folder: Path, depth: int = 0
) -> tuple[Risk, dict[str, str]] | None:
    """The risk in a script that the command runs, and the script, to show to a person."""
    if depth > 3:
        return None
    for name, text, here in _behind(command, folder):
        # A project's own script may clear its own folders. That is what `clean` is for.
        if (found := risk(text, asked)) and (found != "delete" or _FURTHER.search(text)):
            return found, {name: text[:4000]} | opened(text, here, depth + 1)
        if deeper := behind(text, asked, here, depth + 1):
            return deeper[0], {name: text[:4000]} | deeper[1]
    return None


def target(texts: list[str], folder: Path) -> str:
    """The database that a command would reach, without its password."""
    said, found = " ".join(texts), {}
    for name in (".env", ".env.local"):
        found |= dict(_ADDRESS.findall(_read(folder, name)))
    named = [key for key in found if re.search(rf"\b{key}\b", said)]
    for key in named or [key for key in found if _USUAL.search(key)]:
        try:
            address = urlsplit(found[key])
            if address.hostname:
                return f"{address.hostname}{address.path}, from {key} in .env"
        except ValueError:
            continue
    return ""
