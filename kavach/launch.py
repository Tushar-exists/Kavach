"""`kavach claude`: starts Kavach if it isn't running, then the agent, already connected to it."""

import difflib
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

from . import VERSION
from .keys import Keys
from .policy import approved

HOME = Path(os.environ.get("KAVACH_HOME", Path.home() / ".kavach"))
PORT = int(os.environ.get("KAVACH_PORT", "8787"))
ADDRESS = f"http://127.0.0.1:{PORT}"
AGENTS = {
    "claude": ("Claude Code", "https://claude.com/claude-code"),
    "codex": ("Codex", "https://developers.openai.com/codex"),
}


def _call(path: str, method: str = "GET") -> dict:
    request = urllib.request.Request(f"{ADDRESS}{path}", method=method)
    with urllib.request.urlopen(request, timeout=3) as answer:
        return json.loads(answer.read())


def _running() -> bool:
    try:
        health = _call("/health")
    except (urllib.error.URLError, OSError):
        return False
    except ValueError:
        health = {}
    if not health.get("app"):
        raise SystemExit(f"Something else uses port {PORT}. Set KAVACH_PORT to a free one.")
    if health.get("version") != VERSION:
        raise SystemExit("An older Kavach is still running. Run: kavach stop")
    return True


def _agree(rules: Path) -> None:
    """Rules that changed outside the window could be an agent's doing, so a person has to agree."""
    known = approved(rules)
    before = known if known.exists() else Path(__file__).with_name("personal.yaml")
    old = before.read_text("utf-8")
    new = rules.read_text("utf-8", errors="replace") if rules.exists() else old
    if new != old:
        print(
            "Your rules were changed outside the Kavach window:\n"
            if known.exists()
            else "Kavach now keeps a copy of the rules you agree to. Yours differ from the usual:\n"
        )
        for line in difflib.unified_diff(old.splitlines(), new.splitlines(), n=0, lineterm=""):
            if line[0] in "+-" and line[:3] not in ("+++", "---"):
                print("  " + "".join(c if c.isprintable() else "?" for c in line))
        try:
            said = input("\nAre these your rules? [y/N] ") if sys.stdin.isatty() else None
        except EOFError:  # Windows calls an empty input a terminal
            said = None
        if said is None:
            raise SystemExit("\nKavach didn't start. In a terminal, run kavach and answer there.")
        if said.strip().lower() not in ("y", "yes"):
            new = old
            print("Kavach uses the rules without these changes.")
    for file in (known, rules):
        file.write_text(new, encoding="utf-8", newline="\n")


def start() -> bool:
    """Returns True if Kavach had to be started."""
    if _running():
        return False
    HOME.mkdir(parents=True, exist_ok=True)
    rules, log = HOME / "policy.yaml", HOME / "kavach.log"
    _agree(rules)
    env = {
        **os.environ,
        "KAVACH_APP": ADDRESS,
        "KAVACH_POLICY": str(rules),
        "KAVACH_LOG": str(HOME / "audit.jsonl"),
        "KAVACH_KEYS": str(HOME / "keys.json"),
        "PYTHONUTF8": "1",
    }
    # Someone who already sends Claude Code through their own proxy keeps it.
    if proxy := os.environ.get("ANTHROPIC_BASE_URL"):
        env.setdefault("KAVACH_ANTHROPIC_UPSTREAM", proxy)
    apart = (
        {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    print("Starting Kavach...", flush=True)
    with log.open("wb") as out:
        server = subprocess.Popen(
            [sys.executable, "-P", "-m", "kavach", "serve", "--port", str(PORT)],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=out,
            env=env,
            cwd=HOME,
            **apart,
        )
    deadline = time.monotonic() + 90
    while not _running():
        if server.poll() is not None or time.monotonic() > deadline:
            raise SystemExit(f"Kavach couldn't start. {log} says why.")
        time.sleep(0.2)
    return True


def open_app(args=None) -> int:
    start()
    _call("/api/open", "POST")
    print(f"Kavach is open in your browser. Its files are in {HOME}")
    return 0


def stop(args=None) -> int:
    try:
        _call("/api/stop", "POST")
    except (urllib.error.URLError, OSError):
        print("Kavach isn't running.")
        return 0
    print("Kavach stopped. Agents started with it can't reach their model until it runs again.")
    return 0


def _claude(env: dict) -> list[str]:
    headers = f"x-kavach-project: {env['KAVACH_PROJECT']}"
    if env["KAVACH_KEY"]:
        headers += f"\nx-kavach-key: {env['KAVACH_KEY']}"
    own = env.get("ANTHROPIC_CUSTOM_HEADERS")
    env["ANTHROPIC_BASE_URL"] = ADDRESS
    env["ANTHROPIC_CUSTOM_HEADERS"] = f"{own}\n{headers}" if own else headers
    server = {
        "type": "http",
        "url": f"{ADDRESS}/mcp",
        "headers": {"x-kavach-key": "${KAVACH_KEY:-}"},
    }
    tools = HOME / "mcp.json"
    tools.write_text(json.dumps({"mcpServers": {"kavach": server}}), encoding="utf-8")
    return [f"--mcp-config={tools}"]


def _codex(env: dict) -> list[str]:
    provider = "model_providers.kavach"
    settings = {
        "model_provider": "kavach",
        f"{provider}.name": "Kavach",
        f"{provider}.base_url": f"{ADDRESS}/v1",
        f"{provider}.wire_api": "responses",
        f"{provider}.env_key": "OPENAI_API_KEY",
        f"{provider}.env_http_headers.x-kavach-project": "KAVACH_PROJECT",
        f"{provider}.env_http_headers.x-kavach-key": "KAVACH_KEY",
        "mcp_servers.kavach.url": f"{ADDRESS}/mcp",
        "mcp_servers.kavach.env_http_headers.x-kavach-key": "KAVACH_KEY",
    }
    return [part for name, value in settings.items() for part in ("-c", f"{name}={value}")]


def run(agent: str, given: list[str]) -> int:
    name, site = AGENTS[agent]
    program = shutil.which(agent)
    if program is None:
        print(f"{name} isn't installed. Get it from {site}")
        return 1
    if agent == "codex" and not os.environ.get("OPENAI_API_KEY"):
        print("Codex needs OPENAI_API_KEY to be set when it runs behind Kavach.")
        return 1
    if start():
        _call("/api/open", "POST")
    folder, keys = Path.cwd(), Keys(HOME / "keys.json")
    env = {**os.environ, "KAVACH_PROJECT": quote(str(folder), safe="/:\\ "), "KAVACH_KEY": ""}
    session = ""
    if keys.all():  # once there is one key, every request needs one
        session = f"{folder.name} {secrets.token_hex(3)}"
        env["KAVACH_KEY"] = keys.add(session)
    setup = _claude(env) if agent == "claude" else _codex(env)
    # Ctrl+C belongs to the agent. This only waits for it to finish.
    signal.signal(signal.SIGINT, lambda *_: None)
    try:
        return subprocess.call([program, *setup, *given], env=env)
    finally:
        if session:
            keys.remove(session)
