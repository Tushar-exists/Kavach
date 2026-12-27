"""Guards an app you built, when its model's address is changed to Kavach's. No code changes.

Here the person typing is a stranger, unlike in agents.py, where it is your own developer. So what
they type is checked for attacks too, and nobody is there to approve a risky step: it is refused.
"""

import json
import re
import time
from functools import lru_cache
from typing import Any

from .agents import (
    REMOVED,
    AgentGuard,
    AgentReview,
    MessagesReply,
    ResponsesReply,
    Tail,
    _after_last,
    _find_again,
)
from .classifier import screen
from .guard import REFUSAL
from .pictures import Pictures
from .pii import Vault
from .policy import Policy
from .tools import Judged, Tools, map_strings

_USER_TEXT = ("text", "input_text")
_NAME = re.compile(r"[^a-z0-9]+")


def slug(name: str) -> str:
    return _NAME.sub("-", name.lower()).strip("-")[:40] or "app"


@lru_cache(maxsize=2048)
def _attack(text: str, threshold: float) -> tuple[str, ...]:
    return tuple(f.check for f in screen(text, threshold))


class AppGuard(AgentGuard):
    def __init__(self, policy: Policy):
        super().__init__(policy)
        mask = list(dict.fromkeys(["secret", *policy.personal_data.mask]))
        tools = policy.tools or Tools(default="allow")
        self.rules = policy.coding.model_copy(
            update={"mask": mask, "tools": tools, "edit_tools": [], "planted": "remove"}
        )

    def _screen(self, items: list[dict], review: AgentReview) -> list[dict]:
        """An attack in the newest message is refused. An older one was, so it's only taken out."""
        now = _after_last(items, lambda i: i.get("role") == "assistant")
        out = []
        for n, item in enumerate(items):
            if item.get("role") == "user":

                def check(text: str, new: bool = n >= now) -> str:
                    checks = _attack(text, self.policy.attack_threshold)
                    actions = {self.policy.attack_action.get(c, "block"): c for c in checks}
                    for rule in self.policy.custom_hits(text, "request"):
                        actions[rule.action] = "custom"
                    if "block" not in actions:
                        return text
                    if new:
                        review.attack = actions["block"]
                    return REMOVED

                item = {**item, "content": _map_user_text(item.get("content"), check)}
            out.append(item)
        return out

    def check_messages(self, body: dict) -> tuple[dict, AgentReview]:
        return self._after_screening(body, "messages", super().check_messages)

    def check_responses(self, body: dict) -> tuple[dict, AgentReview]:
        if isinstance(body.get("input"), str):
            body = {**body, "input": [{"role": "user", "content": body["input"]}]}
        return self._after_screening(body, "input", super().check_responses)

    def check_chat(self, body: dict) -> tuple[dict, AgentReview]:
        return self._after_screening(body, "messages", self._chat)

    def _after_screening(self, body: dict, key: str, check) -> tuple[dict, AgentReview]:
        found = AgentReview(Vault([]))
        items = self._screen(body.get(key) or [], found)
        body, review = check({**body, key: items})
        review.attack = found.attack
        review.pictures = Pictures(body)
        review.most = self.policy.personal_data.most_in_reply
        return body, review

    def _chat(self, body: dict) -> tuple[dict, AgentReview]:
        """OpenAI's Chat Completions format, which most other providers speak too."""
        review = AgentReview(Vault(self.rules.mask, search=_find_again))
        messages = body["messages"]
        now = _after_last(messages, lambda m: m.get("role") == "assistant")
        start, out = None, []
        for n, message in enumerate(messages):
            if n == now:
                start = review.vault.counts()
            message, role = dict(message), message.get("role")
            if role in ("tool", "function"):
                message["content"] = self._read(message.get("content"), review, n >= now)
            else:
                message["content"] = self._content(message.get("content"), review)
            if message.get("tool_calls"):
                message["tool_calls"] = map_strings(message["tool_calls"], review.vault.mask)
            if role in ("user", "system", "developer"):
                review.trusted += "\n".join(_texts(message["content"])) + "\n"
            out.append(message)
        self._count_new(review, start)
        return {**body, "messages": out}, review

    def fill(self, name: str, arguments: Any, judged: Judged, review: AgentReview) -> Any:
        """The app's tools run on its own server, which had the real values to begin with."""
        if self.policy.tools:
            return super().fill(name, arguments, judged, review)
        return map_strings(arguments, review.vault.restore)

    def explain(self, judged: Judged) -> str:
        return "I can't do that here."  # a stranger reads this, so it says nothing about the rules


class ChatReply:
    """Checks a reply in the Chat Completions format, whole or piece by piece."""

    def __init__(self, guard: AgentGuard, review: AgentReview):
        self.guard, self.review = guard, review
        self.calls: dict[int, dict[int, dict]] = {}  # by choice, then by place in the list
        self.tails: dict[int, Tail] = {}

    def whole(self, body: dict) -> dict:
        choices = []
        for choice in body.get("choices") or []:
            message = dict(choice.get("message") or {})
            if isinstance(message.get("content"), str):
                message["content"] = self.review.show(message["content"])
            reason = choice.get("finish_reason")
            if calls := message.pop("tool_calls", None):
                kept, refused = self._judge(calls)
                if kept:
                    message["tool_calls"] = kept
                else:
                    reason = "stop"
                if refused:
                    message["content"] = "\n\n".join(
                        filter(None, [message.get("content"), refused])
                    )
            choices.append({**choice, "message": message, "finish_reason": reason})
        return {**body, "choices": choices}

    def feed(self, chunk: dict) -> list[dict]:
        choices = []
        for choice in chunk.get("choices") or []:
            index, delta = choice.get("index", 0), dict(choice.get("delta") or {})
            tail = self.tails.setdefault(index, Tail(self.review))
            for piece in delta.pop("tool_calls", None) or []:
                self._collect(index, piece)
            if isinstance(delta.get("content"), str):
                delta["content"] = tail.feed(delta["content"])
            reason = choice.get("finish_reason")
            if reason:
                rest = tail.flush()
                kept, refused = self._judge(list(self.calls.pop(index, {}).values()))
                if rest or refused:
                    delta["content"] = (delta.get("content") or "") + rest + refused
                if kept:
                    delta["tool_calls"] = [{**call, "index": i} for i, call in enumerate(kept)]
                elif refused:
                    reason = "stop"
            choices.append({**choice, "delta": delta, "finish_reason": reason})
        return [{**chunk, "choices": choices}]

    def _collect(self, choice: int, piece: dict) -> None:
        calls = self.calls.setdefault(choice, {})
        at = piece.get("index", len(calls))
        call = calls.setdefault(at, {"type": "function", "function": {"name": "", "arguments": ""}})
        given = piece.get("function") or {}
        call["function"]["name"] += given.get("name") or ""
        call["function"]["arguments"] += given.get("arguments") or ""
        call.update({k: v for k, v in piece.items() if k not in ("index", "function") and v})

    def _judge(self, calls: list[dict]) -> tuple[list[dict], str]:
        kept, refused = [], []
        for n, call in enumerate(calls):
            inner = call.get("function") or call.get("custom") or {}
            key = "arguments" if "function" in call else "input"
            name, given = str(inner.get("name") or ""), inner.get(key) or ""
            try:
                arguments = json.loads(given or "{}")
            except json.JSONDecodeError:
                arguments = given
            judged = self.guard.judge(call.get("id") or f"call_{n}", name, arguments, self.review)
            if judged.decision != "allow":
                refused.append(self.guard.explain(judged))
                continue
            filled = self.guard.fill(name, arguments, judged, self.review)
            text = filled if isinstance(filled, str) else json.dumps(filled, ensure_ascii=False)
            kept.append(
                {**call, "function" if "function" in call else "custom": {**inner, key: text}}
            )
        return kept, "\n".join(dict.fromkeys(refused))


REPLIES = {"messages": MessagesReply, "responses": ResponsesReply, "chat": ChatReply}


def refusal(kind: str, model: str, request_id: str) -> tuple[dict, list[dict]]:
    """An ordinary answer that says no, whole and as a stream, so that the app needs no new code."""
    now = int(time.time())
    if kind == "chat":
        base = {"id": request_id, "created": now, "model": model}
        said = {"role": "assistant", "content": REFUSAL}
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        choice = {"index": 0, "message": said, "finish_reason": "stop"}
        chunk = {**base, "object": "chat.completion.chunk"}
        return (
            {**base, "object": "chat.completion", "choices": [choice], "usage": usage},
            [
                {**chunk, "choices": [{"index": 0, "delta": said, "finish_reason": None}]},
                {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ],
        )
    if kind == "messages":
        text = {"type": "text", "text": REFUSAL}
        base = {
            "id": request_id,
            "type": "message",
            "role": "assistant",
            "model": model,
            "stop_sequence": None,
            "usage": {"input_tokens": 0, "output_tokens": 0},
        }
        start = {**base, "content": [], "stop_reason": None}
        delta = {"type": "text_delta", "text": REFUSAL}
        end = {"stop_reason": "end_turn", "stop_sequence": None}
        return (
            {**base, "content": [text], "stop_reason": "end_turn"},
            [
                {"type": "message_start", "message": start},
                {"type": "content_block_start", "index": 0, "content_block": {**text, "text": ""}},
                {"type": "content_block_delta", "index": 0, "delta": delta},
                {"type": "content_block_stop", "index": 0},
                {"type": "message_delta", "delta": end, "usage": {"output_tokens": 0}},
                {"type": "message_stop"},
            ],
        )
    item = {
        "type": "message",
        "id": f"msg_{request_id}",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": REFUSAL, "annotations": []}],
    }
    usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    base = {
        "id": f"resp_{request_id}",
        "object": "response",
        "created_at": now,
        "model": model,
        "error": None,
        "incomplete_details": None,
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
    }
    whole = {**base, "status": "completed", "output": [item], "usage": usage}
    made = {**base, "status": "in_progress", "output": []}
    events = [
        {"type": "response.created", "response": made},
        *ResponsesReply.pieces(0, item),
        {"type": "response.completed", "response": whole},
    ]
    return whole, [{**event, "sequence_number": n} for n, event in enumerate(events)]


def _texts(content: Any) -> list[str]:
    if isinstance(content, str):
        return [content]
    return [b.get("text") or "" for b in content or [] if b.get("type") in _USER_TEXT]


def _map_user_text(content: Any, change) -> Any:
    if isinstance(content, str):
        return change(content)
    if not isinstance(content, list):
        return content
    return [
        {**b, "text": change(b["text"])}
        if b.get("type") in _USER_TEXT and isinstance(b.get("text"), str)
        else b
        for b in content
    ]
