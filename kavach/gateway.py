"""The routes coding agents use: Claude Code, Codex, and any agent that asks over MCP."""

import asyncio
import json
import threading
import time
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import PurePath
from typing import Any
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from .agents import AgentGuard, MessagesReply, ResponsesReply
from .app import PAUSED, App, check_origin, folder_of
from .audit import AuditLog
from .guard import Guard
from .keys import PREFIX, Keys
from .mcp import Mcp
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
}
_NOT_BACK = {"content-length", "content-encoding", "transfer-encoding", "connection", "set-cookie"}
# A call that waits for a person holds a thread, so replies don't share the server's own pool.
_REPLIES = ThreadPoolExecutor(64, "reply")
# Sent while a call waits, so the agent knows the connection is alive.
_ALIVE = {"anthropic": 'event: ping\ndata: {"type": "ping"}\n\n', "openai": ": waiting\n\n"}


class Upstreams:
    """Where requests go, and the provider keys that people with a Kavach key may use."""

    def __init__(self, anthropic: str, openai: str, keys: dict[str, str | None], transport=None):
        self.urls = {"anthropic": anthropic.rstrip("/"), "openai": openai.rstrip("/")}
        self.keys = keys
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(600, connect=15), transport=transport)

    def headers(self, provider: str, request: Request) -> dict[str, str]:
        sent = {k: v for k, v in request.headers.items() if k not in _OURS}
        given = [sent.get("x-api-key", ""), sent.get("authorization", "")]
        if not any(PREFIX in value for value in given):
            return sent  # the caller's own login or key
        sent.pop("x-api-key", None)
        sent.pop("authorization", None)
        key = self.keys.get(provider)
        if not key:
            raise HTTPException(401, f"The gateway has no {provider} key to use for you.")
        if provider == "anthropic":
            return {**sent, "x-api-key": key}
        return {**sent, "authorization": f"Bearer {key}"}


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
    return f"event: {data['type']}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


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
    router = APIRouter()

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

    async def forward(request: Request, provider: str, path: str, body: dict | None):
        url = f"{upstreams.urls[provider]}{path}"
        sending = upstreams.client.build_request(
            request.method,
            url,
            params=request.query_params,
            headers=upstreams.headers(provider, request),
            json=body,
        )
        return await upstreams.client.send(sending, stream=True)

    async def relay(request: Request, provider: str, path: str, record: bool = True):
        who = key_owner(keys, request)
        check_origin(request)
        if app and app.paused:
            return refuse(provider, PAUSED, 400)
        # One set of rules for the whole turn, even if they are changed while it runs.
        policy = rules.policy
        guard = AgentGuard(policy)
        check, make_reply = (
            (guard.check_messages, MessagesReply)
            if provider == "anthropic"
            else (guard.check_responses, ResponsesReply)
        )
        try:
            body = await request.json()
            started = time.perf_counter()
            body, review = await asyncio.to_thread(check, body)
        except (ValueError, TypeError, AttributeError, KeyError):
            return refuse(provider, "Kavach couldn't read this request.", 400)
        request_id, model = f"kavach-{uuid4().hex}", str(body.get("model"))
        name = "claude-code" if provider == "anthropic" else "codex"
        folder, gone = folder_of(request), threading.Event()
        project = {"project": PurePath(folder).name} if folder else {}
        if app and record:
            app.heard(name, folder)
        allowed = policy.models.permits(model)
        if record:
            log(
                request_id,
                who,
                name,
                model,
                action=review.action if allowed else "block",
                rules=[] if allowed else ["KV-MODEL-01"],
                masked=review.masked,
                planted=review.planted,
                guard_ms=round((time.perf_counter() - started) * 1000, 2),
                **project,
            )
        if not allowed:
            return refuse(provider, f"Your policy doesn't approve the model {model}.", 403)

        def on_call(judged: Judged, given: Any) -> None:
            action = {"ask": "hold"}.get(judged.decision, judged.decision)
            tool = {"name": judged.name, "decision": judged.decision, "reason": judged.reason}
            # Proves later which call this was, to someone who has it. The call isn't kept.
            text = given if isinstance(given, str) else json.dumps(given, sort_keys=True)
            tool["print"] = sha256(text.encode("utf-8", "replace")).hexdigest()
            if judged.by_you:
                tool["by_you"] = True
            log(request_id, who, name, model, action=action, tools=[tool], **project)

        review.on_call = on_call
        if app:
            review.stopped = lambda: PAUSED if app.paused else ""
            review.on_ask = lambda judged, given: app.ask(judged, given, name, folder, gone)
        try:
            answer = await forward(request, provider, path, body)
        except httpx.HTTPError as error:
            return refuse(provider, f"Provider failed: {type(error).__name__}", 502)
        headers = {k: v for k, v in answer.headers.items() if k not in _NOT_BACK}
        if "text/event-stream" in answer.headers.get("content-type", ""):
            checked = _stream(answer, make_reply(guard, review), _ALIVE[provider], gone)
            return StreamingResponse(checked, answer.status_code, headers)
        raw = await answer.aread()
        await answer.aclose()
        if record and answer.is_success:
            whole = await asyncio.get_running_loop().run_in_executor(
                _REPLIES, make_reply(guard, review).whole, json.loads(raw)
            )
            raw = json.dumps(whole, ensure_ascii=False).encode()
        return Response(raw, answer.status_code, headers)

    async def _stream(
        answer: httpx.Response, reply, alive: str, gone: threading.Event
    ) -> AsyncIterator[str]:
        loop = asyncio.get_running_loop()
        try:
            async for data in _events(answer):
                if data == "[DONE]":
                    yield "data: [DONE]\n\n"
                    continue
                work = loop.run_in_executor(_REPLIES, reply.feed, json.loads(data))
                while not (await asyncio.wait({work}, timeout=5))[0]:
                    yield alive
                ready = work.result()
                # While a call is being checked the agent still hears something, so it waits.
                yield "".join(map(_event, ready)) or ": checking\n\n"
        finally:
            gone.set()  # the agent stopped listening, so nothing waits for an answer
            await answer.aclose()

    @router.post("/v1/messages")
    async def messages(request: Request):
        return await relay(request, "anthropic", "/v1/messages")

    @router.post("/v1/messages/count_tokens")
    async def count_tokens(request: Request):
        return await relay(request, "anthropic", "/v1/messages/count_tokens", record=False)

    @router.post("/v1/responses")
    async def responses(request: Request):
        return await relay(request, "openai", "/responses")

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
