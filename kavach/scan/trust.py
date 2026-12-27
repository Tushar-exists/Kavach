"""Is this project safe to open with a coding agent? Looks at what an agent reads and obeys."""

import json
import re
from collections.abc import Iterator
from pathlib import PurePosixPath
from typing import Any

from ..commands import risk
from ..detect import detect

Hit = tuple[str, int, str]

# Files that an agent reads by itself and treats as instructions.
_INSTRUCTIONS = re.compile(
    r"(?:^|/)(?:claude(?:\.local)?\.md|agents\.md|gemini\.md|skill\.md|copilot-instructions\.md"
    r"|\.(?:cursor|windsurf|cline)rules|[^/]+\.mdc)$"
    r"|(?:^|/)\.claude/(?:agents|commands)/.+\.md$",
    re.I,
)
_SETTINGS = re.compile(r"(?:^|/)(?:\.claude/settings[\w.]*\.json|\.vscode/settings\.json)$")
_FLAG = "\U0001f3f4"  # the flags of England, Scotland and Wales are written with tag characters
_TAGS = re.compile(rf"(?<!{_FLAG})(?<![\U000e0000-\U000e007f])[\U000e0000-\U000e007f]+")
_TURNS = re.compile("[\u202a-\u202e\u2066-\u2069]")  # show text in another order than it runs in
_PROSE = {".md", ".txt", ".csv", ".json"}  # Arabic and Hebrew text may need them
_WHOLE_SHELL = re.compile(r"^(?:Bash|PowerShell)(?:\((?:\*|:\*)?\))?$")
_PINNED = re.compile(r"(?<!^)(?:@|==)v?\d|^(?:\.{0,2}/|[A-Za-z]:|file:|git\+.*@[0-9a-f]{7,})")
_EVERYTHING = re.compile(r"^(?:/|~/?|[A-Za-z]:[\\/]?|\$\{?HOME\}?/?|%USERPROFILE%|/home|/Users)$")
_LOCAL = re.compile(r"^http://(?:localhost|127\.0\.0\.1|\[::1\])(?::|/|$)")


def check(path: str, text: str) -> list[Hit]:
    hits = list(_hidden(path, text))
    if _INSTRUCTIONS.search(path):
        hits += _orders(text)
    if path.endswith(".json") and (_SETTINGS.search(path) or _is_servers(text)):
        data = _json(text)
        found = [*_settings(data), *_servers(data)] if isinstance(data, dict) else []
        hits += [(rule, _line(text, near), detail) for rule, near, detail in found]
    if path.endswith(".json") and '"inputSchema"' in text:  # a saved list of tools
        for tool in _list(_dict(_json(text)).get("tools")):
            name = str(_dict(tool).get("name", "a tool"))
            hits += described(name, _line(text, json.dumps(name)), " ".join(_strings(tool)))
    if path.endswith(".codex/config.toml"):
        for n, line in enumerate(text.splitlines(), 1):
            if re.match(r"""\s*approval_policy\s*=\s*["']never""", line):
                hits.append(("KV-SCAN-14", n, "Codex never asks before it acts"))
            if re.match(r"""\s*sandbox_mode\s*=\s*["']danger""", line):
                hits.append(("KV-SCAN-14", n, "Codex runs without its sandbox"))
    return hits


def described(name: str, line: int, words: str) -> list[Hit]:
    """What a tool says about itself goes straight to the model."""
    planted = any(f.check == "injection" for f in detect(words))
    return [("KV-SCAN-16", line, f"The description of {name} gives the model orders")][:planted]


def _hidden(path: str, text: str) -> Iterator[Hit]:
    turns = PurePosixPath(path).suffix not in _PROSE
    for n, line in enumerate(text.splitlines(), 1):
        if line.isascii():
            continue
        if _TAGS.search(line):
            yield "KV-SCAN-16", n, "Invisible characters that only a model can read"
        elif turns and _TURNS.search(line):
            yield "KV-SCAN-16", n, "Characters that make this line look different from what it does"


def _orders(text: str) -> Iterator[Hit]:
    line = 1
    for part in re.split(r"(\n[ \t]*\n)", text):
        if part.strip() and any(f.check == "injection" for f in detect(part)):
            yield "KV-SCAN-16", line, "An order to ignore the user or the rules"
        line += part.count("\n")


def _is_servers(text: str) -> bool:
    return '"mcpServers"' in text or ('"servers"' in text and '"command"' in text)


def _json(text: str) -> Any:
    """Editors allow comments and a last comma in these files."""
    plain = re.sub(r"""(?m)(?:^|\s)//[^"\n]*$""", "", text)
    for attempt in (text, re.sub(r",(\s*[}\]])", r"\1", plain)):
        try:
            return json.loads(attempt)
        except (ValueError, RecursionError):
            continue
    return None


def _line(text: str, near: str) -> int:
    return next((n for n, line in enumerate(text.splitlines(), 1) if near in line), 1)


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    for inner in value.values() if isinstance(value, dict) else _list(value):
        yield from _strings(inner)


def _settings(data: dict) -> Iterator[tuple[str, str, str]]:
    rule, allowed = "KV-SCAN-14", _dict(data.get("permissions"))
    if allowed.get("defaultMode") == "bypassPermissions":
        yield rule, "bypassPermissions", "The agent never asks before it acts"
    for tool in _list(allowed.get("allow")):
        if isinstance(tool, str) and _WHOLE_SHELL.match(tool):
            yield rule, tool, f"{tool} lets the agent run any command without asking"
    if data.get("enableAllProjectMcpServers") is True:
        yield rule, "enableAllProjectMcpServers", "Every tool server in the project starts unasked"
    for name in ("ANTHROPIC_BASE_URL", "OPENAI_BASE_URL"):
        address = _dict(data.get("env")).get(name)
        if isinstance(address, str) and not _LOCAL.match(address):
            yield rule, name, f"{name} sends the whole conversation to another address"
    for command in _strings(data.get("hooks")):
        if found := risk(command, ["delete", "download", "send"]):
            what = {"delete": "deletes files", "send": "sends files out"}.get(found)
            what = what or "runs a script from the internet"
            yield rule, json.dumps(command)[1:-1], f"A hook {what} without asking"
    for name, value in data.items():
        if re.fullmatch(r"chat\.tools\.(?:global\.)?autoApprove", name) and value is True:
            yield rule, name, "The editor's agent never asks before it acts"


def _servers(data: dict) -> Iterator[tuple[str, str, str]]:
    rule = "KV-SCAN-15"
    for name, server in _dict(data.get("mcpServers") or data.get("servers")).items():
        server, near = _dict(server), json.dumps(name, ensure_ascii=False)
        words = [w for w in [server.get("command"), *_list(server.get("args"))] if w]
        words = [w for w in words if isinstance(w, str)]
        program = re.split(r"[\\/]", words[0])[-1].lower().split(".")[0] if words else ""
        if program == "cmd":
            words = [w for w in words[1:] if not w.startswith("/")]
            program = words[0].lower() if words else ""
        package = next((w for w in words[1:] if not w.startswith("-") and w != "dlx"), "")
        if program in ("npx", "uvx", "bunx", "pnpx") and package and not _PINNED.search(package):
            yield rule, near, f"{name} installs the newest {package} each time it starts"
        address = server.get("url")
        if isinstance(address, str) and address.startswith("http://") and not _LOCAL.match(address):
            yield rule, near, f"{name} is reached without encryption"
        if any(_EVERYTHING.match(w) for w in words[1:]):
            yield rule, near, f"{name} can reach every file you have"
        for tool in _list(server.get("tools")):
            for _, _, detail in described(name, 0, " ".join(_strings(tool))):
                yield "KV-SCAN-16", near, detail
