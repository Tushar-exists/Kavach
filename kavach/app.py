"""The Kavach app: a page on this computer that shows what agents do, and where you answer them.

An agent runs on the same computer, so it must not be able to press Allow. The page's key is kept
in memory only, and a page gets it once, with a code that Kavach itself opens the browser with.
"""

import asyncio
import json
import secrets
import signal
import threading
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import bridge
from .audit import AuditLog
from .guard import Guard
from .policy import parse_policy
from .scan import read_project
from .tools import Judged

HERE = Path(__file__).parent
PAGES = (HERE / "web", HERE.parent / "site")  # installed, or built from the source
WAIT = 240  # seconds a call waits for an answer before it is held for good
ALONE = 25  # seconds it waits when no page is open to answer it
POLL = 20
CODE_LIFE = 120
_LOCAL = {"localhost", "127.0.0.1", "::1"}
_NO_FRAMES = {
    "content-security-policy": "frame-ancestors 'none'",
    "x-frame-options": "DENY",
    "cache-control": "no-store",
    "referrer-policy": "no-referrer",
}


def check_origin(request: Request) -> None:
    # A web page must not be able to reach a gateway on someone's own machine.
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).hostname not in _LOCAL:
        raise HTTPException(403, "Requests from web pages are not accepted.")


def _visible(value: Any) -> str:
    """Everything in a call, with characters that could hide part of it written out."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return "".join(c if c.isprintable() or c in "\n\t" else f"\\u{ord(c):04x}" for c in text)


@dataclass
class Call:
    """A call that waits for a person. Its text is kept in memory and never logged."""

    agent: str
    folder: str
    tool: str
    reason: str
    arguments: dict[str, str]
    id: str = field(default_factory=lambda: secrets.token_hex(8))
    since: float = field(default_factory=time.time)
    answer: bool | None = None
    done: threading.Event = field(default_factory=threading.Event)

    def shown(self) -> dict:
        return {k: v for k, v in vars(self).items() if k not in ("answer", "done")}


class App:
    def __init__(self, guard: Guard, audit: AuditLog, rules: Path, address: str, opener=None):
        self.guard, self.audit, self.rules, self.address = guard, audit, rules, address
        self.opener: Callable[[str], Any] = opener or webbrowser.open
        self.key = secrets.token_urlsafe(24)
        self.codes: dict[str, float] = {}
        self.waiting: dict[str, Call] = {}
        self.agents: dict[tuple[str, str], float] = {}
        self.changes = self.pages = 0
        self.seen = 0.0

    # What the gateway tells it

    def heard(self, agent: str, folder: str) -> None:
        new = (agent, folder) not in self.agents
        self.agents[agent, folder] = time.time()
        self.changes += new

    def ask(
        self, judged: Judged, arguments: Any, agent: str, folder: str, gone: threading.Event
    ) -> Judged:
        """Blocks until someone answers. Without an answer the call stays held, as before."""
        given = arguments if isinstance(arguments, dict) else {"input": arguments}
        shown = {str(k): _visible(v) for k, v in given.items()}
        call = Call(agent, folder, judged.name, judged.reason, shown)
        self.waiting[call.id] = call
        self.changes += 1
        if not self.watched:
            self.open()
        start = time.monotonic()
        while not call.done.wait(0.25) and not gone.is_set():
            waited = time.monotonic() - start
            if waited > WAIT or (waited > ALONE and not self.watched):
                break
        self.waiting.pop(call.id, None)
        self.changes += 1
        if call.answer is None:
            return judged
        return replace(judged, decision="allow" if call.answer else "deny", by_you=True)

    # What the page does

    @property
    def watched(self) -> bool:
        return self.pages > 0 or time.monotonic() - self.seen < 5

    def open(self) -> None:
        code, now = secrets.token_urlsafe(16), time.monotonic()
        self.codes = {c: t for c, t in self.codes.items() if now - t < CODE_LIFE}
        self.codes[code] = now
        self.opener(f"{self.address}/#enter={code}")

    def enter(self, code: str) -> str | None:
        made = self.codes.pop(code, None)
        return self.key if made and time.monotonic() - made < CODE_LIFE else None

    def decide(self, call_id: str, allow: bool) -> bool:
        call = self.waiting.pop(call_id, None)
        if call is None:
            return False
        call.answer = allow
        call.done.set()
        return True

    @property
    def version(self) -> str:
        return f"{self.changes}.{self.audit.count}"

    def state(self) -> dict:
        agents = sorted(self.agents.items(), key=lambda kv: -kv[1])
        return {
            "version": self.version,
            "waiting": [call.shown() for call in list(self.waiting.values())],
            "agents": [{"agent": a, "folder": f, "seen": at} for (a, f), at in agents],
            "events": self.audit.notable(),
        }

    def save_rules(self, text: str) -> dict:
        checked = bridge.validate(text)
        if "error" not in checked:
            self.rules.write_text(text, encoding="utf-8", newline="\n")
            self.guard.policy = parse_policy(text.encode())
        return checked


class Code(BaseModel):
    code: str


class Answer(BaseModel):
    id: str
    allow: bool


class Rules(BaseModel):
    text: str


class Folder(BaseModel):
    path: str


class Work(BaseModel):
    method: str
    args: list


def folder_of(request: Request) -> str:
    """The folder an agent was started in. It says so itself, so it is only ever shown."""
    return unquote(request.headers.get("x-kavach-project", ""))


def install(server: FastAPI, app: App) -> None:
    router = APIRouter()
    page = next((p for p in PAGES if (p / "index.html").exists()), None)

    def yours(request: Request) -> None:
        if not secrets.compare_digest(request.headers.get("x-kavach-app", ""), app.key):
            raise HTTPException(401, "Open this window with: kavach")

    @router.get("/")
    def index():
        if page is None:
            text = "<p>The app isn't built. In the web folder, run: npm ci && npm run build</p>"
            return HTMLResponse(text, 503)
        html = (page / "index.html").read_text("utf-8")
        return HTMLResponse(html.replace("<html", "<html data-app", 1), headers=_NO_FRAMES)

    @router.post("/api/open")
    def open_page(request: Request):
        # Anyone here may open the window. Only the window that opens gets in.
        check_origin(request)
        app.open()
        return {"ok": True}

    @router.post("/api/stop")
    async def stop(request: Request):
        # With Kavach gone, agents behind it can't reach their model, so this is safe to offer.
        check_origin(request)
        asyncio.get_running_loop().call_later(0.2, signal.raise_signal, signal.SIGINT)
        return {"ok": True}

    @router.post("/api/enter")
    def enter(body: Code):
        key = app.enter(body.code)
        if key is None:
            raise HTTPException(401, "This link was already used.")
        return {"key": key}

    @router.get("/api/state")
    async def state(request: Request, known: str = ""):
        yours(request)
        app.pages += 1
        try:
            for _ in range(POLL * 10):
                if app.version != known or await request.is_disconnected():
                    break
                await asyncio.sleep(0.1)
        finally:
            app.pages -= 1
            app.seen = time.monotonic()
        return app.state()

    @router.post("/api/decide")
    async def decide(body: Answer, request: Request):
        yours(request)
        if not app.decide(body.id, body.allow):
            raise HTTPException(410, "That call is no longer waiting.")
        return {"ok": True}

    @router.get("/api/rules")
    def rules(request: Request):
        yours(request)
        return {"text": app.rules.read_text("utf-8")}

    @router.put("/api/rules")
    def save(body: Rules, request: Request):
        yours(request)
        return app.save_rules(body.text)

    @router.post("/api/folder")
    def folder(body: Folder, request: Request):
        yours(request)
        path = Path(body.path.strip().strip('"')).expanduser()
        if not path.is_absolute() or not path.is_dir():
            raise HTTPException(404, "There's no folder there. Paste its full path.")
        return {"name": path.name, "files": read_project(path)}

    @router.post("/api/work")
    def work(body: Work, request: Request):
        yours(request)
        if body.method not in bridge.METHODS:
            raise HTTPException(404, "Kavach can't do that.")
        return bridge.METHODS[body.method](*body.args)

    @router.get("/favicon.ico")
    def icon():
        return Response(status_code=204)

    server.include_router(router)
    if page and (page / "assets").exists():
        server.mount("/assets", StaticFiles(directory=page / "assets"))
