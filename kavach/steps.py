"""Turns a step that Cursor is about to take into a call that Kavach can judge.

Cursor's messages to its model don't pass through Kavach, so nothing in them can be hidden. What
Kavach can do is stand in front of each step: a command, a tool, an edit, or opening a file.
"""

import json
import re
import shlex
from pathlib import Path
from typing import Any

from .agents import AgentGuard, AgentReview, planted_in, without_orders
from .own import leaves
from .pii import Vault
from .scope import KEYS, ORDERS
from .tools import Judged, map_strings

NOBODY = "Nobody answered in Kavach in time. Ask the person to look at Kavach, then try again."
SHORT = 20  # Cursor before version 3 runs the step anyway after 30 seconds
_DRIVE = re.compile(r"^/([a-zA-Z]:)")


def folder_in(asked: dict) -> str:
    """The project. Cursor writes C: on Windows as /c:"""
    roots = asked.get("workspace_roots")
    place = roots[0] if isinstance(roots, list) and roots else asked.get("cwd")
    return str(Path(_DRIVE.sub(r"\1", place))) if isinstance(place, str) and place else ""


def patience(asked: dict) -> float | None:
    """How long this Cursor waits for an answer, if that isn't long enough."""
    major = re.match(r"\d+", str(asked.get("cursor_version", "")))
    return None if major and int(major[0]) >= 3 else SHORT


def call_in(asked: dict, folder: Path | None = None) -> tuple[str, dict]:
    """The step, named the way Claude Code would name it, so that the same rules fit."""
    event = asked["hook_event_name"]
    if event == "beforeShellExecution":
        return "Bash", {"command": str(asked["command"])}
    given = asked.get("tool_input") or {}
    given = json.loads(given) if isinstance(given, str) else given
    if event == "beforeMCPExecution":
        server = re.sub(r"\W+", "_", str(asked.get("mcp_server_name") or "server"))
        return f"mcp__{server}__{asked['tool_name']}", given
    if event == "preToolUse":
        if asked["tool_name"] == "Delete" and not (folder and leaves(given, folder)):
            place = next((v for k, v in given.items() if "path" in k or "file" in k), "")
            return "Bash", {"command": f"rm {shlex.quote(str(place))}"}
        return "Edit", given
    raise KeyError(event)


def opened(asked: dict) -> Judged | None:
    """A question about a file, if opening it could do harm."""
    text = str(asked.get("content") or "")
    vault = Vault(["secret"])
    vault.mask(text)
    why = KEYS if vault.counts().get("secret") else ORDERS if planted_in(text) else ""
    return Judged("Read", "ask", why) if why else None


def judge(guard: AgentGuard, asked: dict, review: AgentReview) -> Judged | None:
    """None is a step that nobody has to hear about."""
    if asked["hook_event_name"] != "beforeReadFile":
        name, given = call_in(asked, review.folder)
        return guard.judge("step", name, given, review)
    judged, given = opened(asked), {"file_path": str(asked["file_path"])}
    if why := review.stopped():
        judged = Judged("Read", "deny", why)
    if judged and judged.decision == "ask":
        judged = review.on_ask(judged, given)
    if judged:
        review.on_call(judged, given)
    return judged


def cleaned(asked: dict) -> dict:
    """What an MCP tool brought back, without the paragraphs that give the agent orders."""
    try:
        found: Any = json.loads(asked.get("tool_output") or "null")
    except ValueError:
        found = asked["tool_output"]
    clean = map_strings(found, without_orders)
    return {} if clean == found else {"updated_mcp_tool_output": clean}
