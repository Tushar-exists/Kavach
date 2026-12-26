import json
import os
import time
from uuid import uuid4

from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .audit import AuditLog
from .classifier import classify
from .gateway import Upstreams, key_owner, routes
from .guard import REFUSAL, Guard, Review
from .keys import PREFIX, Keys
from .policy import load_policy
from .providers import DemoProvider, HttpProvider, ProviderError

ANTHROPIC, OPENAI = "https://api.anthropic.com", "https://api.openai.com/v1"
CONSOLE = "https://tushar-exists.github.io"


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    model: str
    messages: list[dict] = Field(min_length=1)
    max_tokens: int | None = None
    max_completion_tokens: int | None = None
    stream: bool = False


def _refusal(request_id: str, model: str) -> dict:
    return {
        "id": request_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": REFUSAL},
                "finish_reason": "content_filter",
            }
        ],
    }


def _as_stream(completion: dict):
    # shortcut: the whole reply is checked, then sent as one chunk; check per sentence for voice
    choices = []
    for choice in completion["choices"]:
        delta = dict(choice["message"])
        if delta.get("tool_calls"):
            delta["tool_calls"] = [{"index": i, **c} for i, c in enumerate(delta["tool_calls"])]
        choices.append(
            {
                "index": choice["index"],
                "delta": delta,
                "finish_reason": choice["finish_reason"],
            }
        )
    chunk = {**completion, "object": "chat.completion.chunk", "choices": choices}
    yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
    yield "data: [DONE]\n\n"


def create_app(
    guard: Guard,
    provider,
    audit: AuditLog,
    keys: Keys | None = None,
    upstreams: Upstreams | None = None,
) -> FastAPI:
    app = FastAPI(title="Kavach")
    keys = keys or Keys(audit.path.with_name("keys.json"))
    upstreams = upstreams or Upstreams(ANTHROPIC, OPENAI, {})
    app.include_router(routes(guard.policy, audit, keys, upstreams))
    # The console is a web page. It may read recent decisions, and nothing else.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[CONSOLE],
        allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_methods=["GET"],
        allow_headers=["x-kavach-key"],
    )
    policy_version = f"{guard.policy.name}@{guard.policy.version}"

    def screen_reply(completion: dict, review: Review) -> None:
        for choice in completion["choices"]:
            choice["message"] = guard.check_reply(choice["message"], review)
            if review.blocked:
                choice["finish_reason"] = "content_filter"
            elif review.tools and "tool_calls" not in choice["message"]:
                choice["finish_reason"] = "stop"

    @app.get("/health")
    def health():
        return {"status": "ok", "policy": policy_version}

    @app.post("/v1/chat/completions")
    async def chat(request: ChatRequest, http: Request, authorization: str | None = Header(None)):
        key_owner(keys, http)
        if authorization and authorization.startswith(f"Bearer {PREFIX}"):
            # The provider must never see a Kavach key.
            own = upstreams.keys.get("openai")
            authorization = f"Bearer {own}" if own else None
        request_id = f"kavach-{uuid4().hex}"
        started = time.perf_counter()
        review = guard.check_request(request.model_dump(exclude_none=True))
        guard_seconds = time.perf_counter() - started

        if review.blocked:
            completion = _refusal(request_id, request.model)
        else:
            try:
                completion = await provider.complete(
                    {**review.body, "stream": False}, authorization
                )
            except ProviderError as error:
                audit.write(request_id, guard.policy, review, guard_seconds * 1000)
                return JSONResponse(error.body, error.status)
            started = time.perf_counter()
            screen_reply(completion, review)
            guard_seconds += time.perf_counter() - started

        audit.write(request_id, guard.policy, review, guard_seconds * 1000)
        completion["kavach"] = {
            "request_id": request_id,
            "action": review.action,
            "policy": policy_version,
            "rules": [{"id": r.id, "clauses": r.clauses} for r in review.fired],
            "tools": [
                {"name": t.name, "decision": t.decision, "reason": t.reason} for t in review.tools
            ],
            "held": review.held,
        }
        if request.stream:
            return StreamingResponse(_as_stream(completion), media_type="text/event-stream")
        return completion

    return app


def app_from_env() -> FastAPI:
    classify("warm up")  # train now, not during the first request
    upstream = os.environ.get("KAVACH_UPSTREAM", "demo")
    log = AuditLog(os.environ.get("KAVACH_LOG", "data/audit.jsonl"))
    return create_app(
        Guard(load_policy(os.environ.get("KAVACH_POLICY", "policy.yaml"))),
        DemoProvider() if upstream == "demo" else HttpProvider(upstream),
        log,
        Keys(os.environ.get("KAVACH_KEYS", log.path.with_name("keys.json"))),
        Upstreams(
            os.environ.get("KAVACH_ANTHROPIC_UPSTREAM", ANTHROPIC),
            os.environ.get("KAVACH_OPENAI_UPSTREAM", OPENAI),
            {
                "anthropic": os.environ.get("ANTHROPIC_API_KEY"),
                "openai": os.environ.get("OPENAI_API_KEY"),
            },
        ),
    )
