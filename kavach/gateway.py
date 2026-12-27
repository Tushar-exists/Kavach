"""The routes for coding agents, for agents that ask over MCP, and for apps you built."""

import asyncio
import json
import threading
import time
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path, PurePath
from typing import Any
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.background import BackgroundTask

from .agents import AgentGuard
from .app import PAUSED, App, check_origin, folder_of
from .apps import REPLIES, AppGuard, refusal, slug
from .audit import AuditLog
from .claims import unproven
from .drift import named_in, notice
from .guard import Guard
from .keys import PREFIX, Keys
from .locked import real
from .mcp import Mcp
from .origin import Origin
from .policy import RULE_IDS
from .spending import Meter, Under, add, first_time, stuck_on
from .tools import Judged

# Everything else goes through unchanged, so new features of the agents keep working.
_OURS = {
    "host",
    "content-length",
    "connection",
    "accept-encoding",
    "transfer-encoding",
    "cookie",
    "origin",
    "x-kavach-key",
    "x-kavach-project",
    "x-kavach-user",
}
_NOT_BACK = {"content-length", "content-encoding", "transfer-encoding", "connection", "set-cookie"}
# A call that waits for a person holds a thread, so replies don't share the server's own pool.
_REPLIES = ThreadPoolExecutor(64, "reply")
# Sent while a call waits, so the agent knows the connection is alive.
_STREAM = {"content-type": "text/event-stream", "cache-control": "no-cache"}
_ALIVE = {"anthropic": 'event: ping\ndata: {"type": "ping"}\n\n', "openai": ": waiting\n\n"}


class Upstreams:
    """Where requests go, and the provider keys that people with a Kavach key may use."""

    def __init__(self, anthropic: str, openai: str, keys: dict[str, str | None], transport=None):
        self.urls = {"anthropic": anthropic.rstrip("/"), "openai": openai.rstrip("/")}
        self.keys = keys
        self.home: Path | None = None  # where `kavach lock` keeps the real ones
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(600, connect=15), transport=transport)

    def headers(self, provider: str, request: Request, own: str = "") -> dict[str, str]:
        sent = {k: v for k, v in request.headers.items() if k not in _OURS}
        given = [sent.get("x-api-key", ""), sent.get("authorization", "")]
        if not any(PREFIX in value for value in given):
            return sent  # the caller's own login or key
        sent.pop("x-api-key", None)
        sent.pop("authorization", None)
        stand_in = next((v.removeprefix("Bearer ") for v in given if PREFIX in v), "")
        key = real(self.home, stand_in, own, provider) if self.home and own else ""
        key = key or self.keys.get(provider)
        if not key:
            raise HTTPException(401, f"The gateway has no {provider} key to use for you.")
        if provider == "anthropic":
            return {**sent, "x-api-key": key}
        return {**sent, "authorization": f"Bearer {key}"}


def asking(request: Request, body: dict) -> str:
    """Who uses the app. The app says so, on its own server, where a visitor can't change it."""
    about = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    said = (request.headers.get("x-kavach-user"), body.get("safety_identifier"), body.get("user"))
    return str(next((v for v in (*said, about.get("user_id")) if v), ""))


def key_owner(keys: Keys, request: Request) -> str:
    """The name on the key. Once one key exists, every request needs one."""
    bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
    given = [request.headers.get("x-kavach-key"), request.headers.get("x-api-key"), bearer]
    key = next((k for k in given if k and k.startswith(PREFIX)), None)
    if key is None and not keys.all():
        return ""
    owner = keys.owner(key) if key else None
    if owner is None:
        raise HTTPException(401, "This needs a Kavach key. Run: kavach connect claude")
    return owner


def _event(data: dict) -> str:
    named = f"event: {data['type']}\n" if "type" in data else ""  # Chat Completions has no names
    return f"{named}data: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _events(response: httpx.Response) -> AsyncIterator[str]:
    """The data of each server-sent event."""
    data: list[str] = []
    async for line in response.aiter_lines():
        if line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))
        elif not line and data:
            yield "\n".join(data)
            data = []
    if data:
        yield "\n".join(data)


def routes(
    rules: Guard, audit: AuditLog, keys: Keys, upstreams: Upstreams, app: App | None = None
) -> APIRouter:
    router, running = APIRouter(), Under()
    origin = Origin(audit.path.parent)
    upstreams.home = app.rules.parent if app else None

    def log(request_id: str, who: str, agent: str, model: str, **entry) -> None:
        audit.append(
            {
                "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
                "request_id": request_id,
                "policy": f"{rules.policy.name}@{rules.policy.version}",
                "agent": agent,
                "key": who,
                "model": model,
                **entry,
            }
        )

    def refuse(provider: str, message: str, status: int) -> JSONResponse:
        error = {"type": "permission_error", "message": message}
        body = {"type": "error", "error": error} if provider == "anthropic" else {"error": error}
        return JSONResponse(body, status)

    async def forward(
        request: Request,
        provider: str,
        path: str,
        body: Any,
        base: str | None = None,
        own: str = "",
    ):
        sending = upstreams.client.build_request(
            request.method,
            f"{base or upstreams.urls[provider]}{path}",
            params=request.query_params,
            headers=upstreams.headers(provider, request, own),
            **({"content": body} if isinstance(body, bytes) else {"json": body}),
        )
        return await upstreams.client.send(sending, stream=True)

    async def relay(
        request: Request,
        provider: str,
        path: str,
        kind: str,
        record: bool = True,
        own: str = "",  # the name of an app somebody built, instead of a coding agent
    ):
        known = app.apps().get(own) if app and own else None
        who = "" if known is not None else key_owner(keys, request)
        check_origin(request)
        if app and app.paused:
            return refuse(provider, PAUSED, 400)
        # One set of rules for the whole turn, even if they are changed while it runs.
        policy = rules.policy
        guard = AppGuard(policy) if own else AgentGuard(policy)
        check, make_reply = getattr(guard, f"check_{kind}"), REPLIES[kind]
        try:
            body = await request.json()
            started = time.perf_counter()
            tools = body.get("tools")
            body, review = await asyncio.to_thread(check, body)
            review.stuck = stuck_on(body, policy.spending.same_step)
            review.user = asking(request, body) if own else ""
            if app:
                review.origin, review.trusted = origin, origin.typed(review.trusted)
                review.moved = {} if own else origin.moved(tools)
        except (ValueError, TypeError, AttributeError, KeyError):
            return refuse(provider, "Kavach couldn't read this request.", 400)
        request_id, model = f"kavach-{uuid4().hex}", str(body.get("model"))
        name = "app" if own else "claude-code" if provider == "anthropic" else "codex"
        folder, gone = own or folder_of(request), threading.Event()
        project = {"project": PurePath(folder).name} if folder else {}
        if app and record:
            app.heard(name, folder)
        home, meter, spender = audit.path.parent, Meter(body), f"{name}|{folder}"
        role, most = policy.role_of(who), policy.spending.daily_tokens
        if role:
            review.barred = role.deny_tools
            most = min(filter(None, (most, role.daily_tokens)), default=None)
            spender = who if role.daily_tokens else spender
        allowed = policy.models.permits(model) and (not role or role.models.permits(model))
        passes = record and allowed and not review.attack
        aside = running.enter(home, spender, body, most) if passes else 0
        if aside is None:
            if first_time(home, spender):
                log(request_id, who, name, model, action="limit", limit=most, **project)
            text = f"This reached the daily limit of {most:,} tokens in Kavach's rules."
            return refuse(provider, f"{text} A person can raise it there.", 403)
        broken = [RULE_IDS.get(review.attack, "KV-OWN")] if review.attack else []
        if record:
            log(
                request_id,
                who,
                name,
                model,
                action=review.action if allowed and not broken else "block",
                rules=broken if allowed else ["KV-MODEL-01"],
                masked=review.masked,
                planted=review.planted,
                **({"unread": review.unread} if review.unread else {}),
                guard_ms=round((time.perf_counter() - started) * 1000, 2),
                **project,
            )
        if not allowed:
            return refuse(provider, f"Your policy doesn't approve the model {model}.", 403)
        if review.attack:
            whole, events = refusal(kind, model, request_id)
            if not body.get("stream"):
                return JSONResponse(whole)
            end = ["data: [DONE]\n\n"] if kind == "chat" else []
            return StreamingResponse(iter([*map(_event, events), *end]), 200, _STREAM)

        def on_call(judged: Judged, given: Any) -> None:
            action = {"ask": "hold"}.get(judged.decision, judged.decision)
            tool = {"name": judged.name, "decision": judged.decision, "reason": judged.reason}
            # Proves later which call this was, to someone who has it. The call isn't kept.
            text = given if isinstance(given, str) else json.dumps(given, sort_keys=True)
            tool["print"] = sha256(text.encode("utf-8", "replace")).hexdigest()
            if judged.by_you:
                tool |= {"by_you": True, "seconds": round(judged.seconds, 1)}
            log(request_id, who, name, model, action=action, tools=[tool], **project)

        def on_model(answered: str) -> None:
            if before := notice(home, spender, model, answered):
                moved = {"was": before, "now": answered}
                log(request_id, who, name, model, action="changed", **moved, **project)

        def on_end() -> None:
            running.leave(spender, aside)
            add(home, spender, meter.tokens)
            if review.pictures and (count := len(review.pictures.removed)):
                log(request_id, who, name, model, action="remove", pictures=count, **project)
            if review.kept:
                log(request_id, who, name, model, action="bulk", kept=len(review.kept), **project)
            if not own and not review.judged and (why := unproven(review.said, body)):
                log(request_id, who, name, model, action="claim", why=why, **project)

        review.on_call = on_call
        if app:
            review.stopped = lambda: PAUSED if app.paused else ""
            if not own and folder:
                review.folder = Path(folder)
            if not own:  # a visitor of an app can't wait for you to answer
                review.on_ask = lambda judged, given: app.ask(judged, given, name, folder, gone)
        try:
            answer = await forward(request, provider, path, body, (known or {}).get(provider), own)
        except (httpx.HTTPError, HTTPException) as error:
            running.leave(spender, aside)
            if isinstance(error, HTTPException):
                raise
            return refuse(provider, f"Provider failed: {type(error).__name__}", 502)
        headers = {k: v for k, v in answer.headers.items() if k not in _NOT_BACK}
        if "text/event-stream" in answer.headers.get("content-type", ""):
            reply, alive = make_reply(guard, review), _ALIVE[provider]
            checked = _stream(answer, reply, alive, gone, on_model, meter, on_end)
            return StreamingResponse(checked, answer.status_code, headers)
        raw = await answer.aread()
        await answer.aclose()
        if record and answer.is_success:
            told = json.loads(raw)
            on_model(named_in(told))
            meter.feed(told)
            whole = await asyncio.get_running_loop().run_in_executor(
                _REPLIES, make_reply(guard, review).whole, told
            )
            on_end()
            aside = 0
            raw = json.dumps(whole, ensure_ascii=False).encode()
        running.leave(spender, aside)  # it failed, or it isn't counted
        return Response(raw, answer.status_code, headers)

    async def _stream(
        answer: httpx.Response,
        reply,
        alive: str,
        gone: threading.Event,
        on_model: Callable[[str], None],
        meter: Meter,
        on_end: Callable[[], None],
    ) -> AsyncIterator[str]:
        loop, answered = asyncio.get_running_loop(), ""
        try:
            async for data in _events(answer):
                if data == "[DONE]":
                    yield "data: [DONE]\n\n"
                    continue
                event = json.loads(data)
                meter.feed(event)
                if not answered and (answered := named_in(event)):
                    on_model(answered)
                work = loop.run_in_executor(_REPLIES, reply.feed, event)
                while not (await asyncio.wait({work}, timeout=5))[0]:
                    yield alive
                ready = work.result()
                # While a call is being checked the agent still hears something, so it waits.
                yield "".join(map(_event, ready)) or ": checking\n\n"
        finally:
            on_end()
            gone.set()  # the agent stopped listening, so nothing waits for an answer
            await answer.aclose()

    @router.post("/v1/messages")
    async def messages(request: Request):
        return await relay(request, "anthropic", "/v1/messages", "messages")

    @router.post("/v1/messages/count_tokens")
    async def count_tokens(request: Request):
        path = "/v1/messages/count_tokens"
        return await relay(request, "anthropic", path, "messages", record=False)

    @router.post("/v1/responses")
    async def responses(request: Request):
        return await relay(request, "openai", "/responses", "responses")

    @router.get("/v1/models")
    async def models(request: Request):
        key_owner(keys, request)
        provider = "anthropic" if "anthropic-version" in request.headers else "openai"
        try:
            answer = await forward(
                request, provider, "/v1/models" if provider == "anthropic" else "/models", None
            )
        except httpx.HTTPError as error:
            return refuse(provider, f"Provider failed: {type(error).__name__}", 502)
        raw = await answer.aread()
        await answer.aclose()
        return Response(raw, answer.status_code, media_type="application/json")

    @router.api_route("/app/{name}/{path:path}", methods=["GET", "POST", "DELETE"])
    async def built(name: str, path: str, request: Request):
        """An app somebody built. Its model's address is this one, and nothing else changes."""
        name, path = slug(name), path.removeprefix("v1/").strip("/")
        checked = {
            "chat/completions": ("openai", "chat"),
            "responses": ("openai", "responses"),
            "messages": ("anthropic", "messages"),
        }.get(path)
        if checked and request.method == "POST":
            provider, kind = checked
            place = "/v1/messages" if provider == "anthropic" else f"/{path}"
            return await relay(request, provider, place, kind, own=name)
        # Pictures, sound, embeddings and the like go through as they are, and the log says so.
        known = app.apps().get(name) if app else None
        if known is None:
            key_owner(keys, request)
        check_origin(request)
        provider = "anthropic" if "anthropic-version" in request.headers else "openai"
        if app and app.paused:
            return refuse(provider, PAUSED, 400)
        if ".." in path.split("/"):
            return refuse(provider, "Kavach couldn't read this address.", 400)
        if request.method == "POST":
            log(uuid4().hex, "", "app", "", action="allow", unchecked=path, project=name)
        place = f"/v1/{path}" if provider == "anthropic" else f"/{path}"
        try:
            answer = await forward(
                request, provider, place, await request.body(), (known or {}).get(provider), name
            )
        except httpx.HTTPError as error:
            return refuse(provider, f"Provider failed: {type(error).__name__}", 502)
        headers = {k: v for k, v in answer.headers.items() if k not in _NOT_BACK}
        close = BackgroundTask(answer.aclose)
        return StreamingResponse(
            answer.aiter_bytes(), answer.status_code, headers, background=close
        )

    @router.head("/api/hello")
    def hello():
        return Response()

    @router.post("/mcp")
    async def ask(request: Request):
        key_owner(keys, request)
        check_origin(request)
        try:
            message = await request.json()
        except ValueError:
            message = {}
        status, body = await asyncio.to_thread(Mcp(rules.policy).handle, message)
        return Response(status_code=status) if body is None else JSONResponse(body, status)

    return router
