"""`kavach find`: which AI on this computer runs without Kavach, and what to do about each.

It reads only the names of tools and keys, and it sends nothing anywhere.
"""

import json
import os
import re
import shutil
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

from .launch import HOME
from .locked import loose
from .scan import browser, read_project
from .scan.catalogue import PACKAGES
from .scan.project import CODE, SKIP

GUARDED = {"claude": "Claude Code", "codex": "Codex"}
OTHERS = {
    "gemini": "Gemini CLI",
    "aider": "Aider",
    "cursor": "Cursor",
    "cursor-agent": "Cursor's agent",
    "windsurf": "Windsurf",
    "opencode": "opencode",
    "goose": "Goose",
    "copilot": "GitHub Copilot CLI",
    "ollama": "Ollama",
}
_USES = {
    name: re.compile(
        "|".join(
            rf"^\s*(?:import|from)\s+{re.escape(p)}\b|(?:from|require\(|import)\s*[\"']{re.escape(p)}[\"']"
            for p, called in PACKAGES["provider"].items()
            if called == name
        ),
        re.M,
    )
    for name in set(PACKAGES["provider"].values())
}


def uses(files: dict[str, str]) -> list[str]:
    """The AI providers whose libraries this code loads."""
    code = "\n".join(text for path, text in files.items() if Path(path).suffix in CODE)
    return sorted(name for name, used in _USES.items() if used.search(code))


_PARTS = {"package.json", "requirements.txt", "pyproject.toml", ".env"}


def _servers(home: Path) -> Iterator[tuple[str, str]]:
    """Tool servers that some AI app may start, by the app that lists them."""
    roaming = Path(os.environ.get("APPDATA", home / "Library/Application Support"))
    for app, file in (
        ("Claude Desktop", roaming / "Claude/claude_desktop_config.json"),
        ("Claude Code", home / ".claude.json"),
        ("Cursor", home / ".cursor/mcp.json"),
        ("Windsurf", home / ".codeium/windsurf/mcp_config.json"),
        ("Gemini CLI", home / ".gemini/settings.json"),
    ):
        try:
            listed = json.loads(file.read_text("utf-8")).get("mcpServers")
        except (OSError, ValueError, AttributeError):
            continue
        for name in listed if isinstance(listed, dict) else ():
            if name != "kavach":
                yield app, str(name)


def _projects(root: Path, deep: int = 3) -> Iterator[Path]:
    try:
        inside = list(root.iterdir())
    except OSError:
        return
    if any(p.name in _PARTS for p in inside):
        yield root
    elif deep:
        for place in inside:
            hidden = place.name in SKIP or place.name.startswith(".")
            if not hidden and place.is_dir() and not place.is_symlink():
                yield from _projects(place, deep - 1)


def main(args) -> int:
    root = Path(args.path).resolve()
    try:
        behind = set(json.loads((HOME / "apps.json").read_text("utf-8")))
    except (OSError, ValueError):
        behind = set()
    from .apps import slug

    print("AI tools on this computer")
    for program, name in GUARDED.items():
        if shutil.which(program):
            print(f"  {name}: Kavach guards it when you start it with: kavach {program}")
    for program, name in OTHERS.items():
        if shutil.which(program):
            print(f"  {name}: Kavach can't guard this one yet")
    for app, server in _servers(Path.home()):
        print(f"  {app} can use the tool server {server}")
    print(f"\nAI apps in {root}")
    count = 0
    for folder in _projects(root):
        if count >= 30:
            print("  and maybe more. Name a smaller folder.")
            break
        files = read_project(folder)
        names = uses(files)
        if not names:
            continue
        count += 1
        state = "behind Kavach" if slug(folder.name) in behind else "not guarded yet: kavach on"
        print(f"  {folder}\n    uses {', '.join(names)}, {state}")
        if keys := loose(folder):
            print(f"    a real key is in {keys[0]}: kavach lock")
        for path, (_, line, detail) in islice(browser.check(files), 2):
            print(f"    fix this first: {path}:{line}: {detail}")
    if not count:
        print("  None found. Name the folder that your projects are in: kavach find PATH")
    return 0
