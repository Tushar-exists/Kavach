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
from .switch import _cursors, projects

GUARDED = {"claude": "Claude Code", "codex": "Codex"}
OTHERS = {
    "gemini": "Gemini CLI",
    "aider": "Aider",
    "cursor-agent": "Cursor's agent in the terminal",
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
# Many apps call a model through a framework, or with nothing but its address and a key.
_HINTS = {
    "OpenAI": r"\bOPENAI_(?:API_KEY|BASE_URL|API_BASE)\b|api\.openai\.com|@ai-sdk/openai"
    r"|langchain[_-]openai|@langchain/openai",
    "Anthropic": r"\bANTHROPIC_(?:API_KEY|BASE_URL)\b|api\.anthropic\.com|@ai-sdk/anthropic"
    r"|langchain[_-]anthropic|@langchain/anthropic",
}
_LISTED = re.compile(r"(?:^|/)(?:package\.json|requirements[\w.-]*\.txt|pyproject\.toml)$")


def uses(files: dict[str, str]) -> list[str]:
    """The AI providers whose libraries this code loads."""
    code = "\n".join(text for path, text in files.items() if Path(path).suffix in CODE)
    found = {name for name, used in _USES.items() if used.search(code)}
    lists = "\n".join(text for path, text in files.items() if _LISTED.search(path))
    found |= {name for name, says in _HINTS.items() if re.search(says, f"{code}\n{lists}")}
    for package, name in PACKAGES["provider"].items():
        written = re.escape(package).replace("_", "[_-]")
        if re.search(rf"(?:^|[\"'])\s*{written}(?:[\"']|\s*[=<>~!\[;]|\s*$)", lists, re.M):
            found.add(name)
    return sorted(found)


_PARTS = {"package.json", "requirements.txt", "pyproject.toml", ".env"}
_PARTS |= {"app.py", "main.py", "server.py", "bot.py", "agent.py"}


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
    on = {place["folder"] for place in projects() if place["app"] and place["whole"]}
    from .apps import slug

    print("AI tools on this computer")
    for program, name in GUARDED.items():
        if shutil.which(program):
            way = "in the folders where you type: kavach on"
            if program == "codex":
                way = "when you start it with: kavach codex"
            print(f"  {name}: Kavach guards it {way}")
    if _cursors():
        print("  Cursor: Kavach guards it in the folders where you type: kavach on")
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
        guarded = str(folder) in on or slug(folder.name) in behind
        state = "behind Kavach" if guarded else "not guarded yet: kavach on"
        print(f"  {folder}\n    uses {', '.join(names)}, {state}")
        if keys := loose(folder):
            print(f"    a real key is in {keys[0]}: kavach lock")
        for path, (_, line, detail) in islice(browser.check(files), 2):
            print(f"    fix this first: {path}:{line}: {detail}")
    if not count:
        print("  None found. Name the folder that your projects are in: kavach find PATH")
    return 0
