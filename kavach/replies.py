"""Checks a model's reply before an agent or an app gets it, in each of the three formats.

A reply comes whole or piece by piece. Either way a call is kept back until it has been judged.
"""

import json
import re
from contextlib import suppress

from .agents import AgentGuard, AgentReview, is_call
from .origin import full_name
from .pictures import ready
from .tools import map_strings

_OPEN_TAG = re.compile(r"<[A-Z_0-9]{0,20}$")


class Tail:
    """Puts masked values back into streamed text, even when one is split between two pieces."""

    def __init__(self, review: AgentReview):
        self.review, self.waiting = review, ""

    def feed(self, text: str) -> str:
        text, rest = self.waiting + text, ""
        if self.review.pictures:
            text, rest = ready(text)
        cut = _OPEN_TAG.search(text)
        at = cut.start() if cut and self.review.vault.values else len(text)
        self.waiting = text[at:] + rest
        return self.review.show(text[:at])

    def flush(self) -> str:
        text, self.waiting = self.waiting, ""
        return self.review.show(text) if text else ""


class MessagesReply:
    """Checks a reply in Anthropic's format, whole or event by event."""

    def __init__(self, guard: AgentGuard, review: AgentReview):
        self.guard, self.review = guard, review
        self.calls: dict[int, dict] = {}
        self.tails: dict[int, Tail] = {}
        self.kept = self.stopped = 0

    def whole(self, body: dict) -> dict:
        content = [self._block(block) for block in body.get("content") or []]
        return {**body, "content": content, **self._stop(body.get("stop_reason"))}

    def feed(self, event: dict) -> list[dict]:
        kind, index = event.get("type"), event.get("index")
        if kind == "content_block_start":
            block = event["content_block"]
            if block.get("type") == "tool_use":
                self.calls[index] = {"block": block, "json": ""}
                return []
            if block.get("type") == "text":
                self.tails[index] = Tail(self.review)
        elif kind == "content_block_delta":
            delta = event["delta"]
            if index in self.calls:
                self.calls[index]["json"] += delta.get("partial_json", "")
                return []
            if delta.get("type") == "text_delta" and index in self.tails:
                text = self.tails[index].feed(delta["text"])
                return [{**event, "delta": {**delta, "text": text}}] if text else []
        elif kind == "content_block_stop":
            if index in self.calls:
                return self._release(index)
            if index in self.tails and (rest := self.tails[index].flush()):
                delta = {"type": "text_delta", "text": rest}
                return [{"type": "content_block_delta", "index": index, "delta": delta}, event]
        elif kind == "message_delta":
            delta = event["delta"]
            return [{**event, "delta": {**delta, **self._stop(delta.get("stop_reason"))}}]
        return [event]

    def _release(self, index: int) -> list[dict]:
        call = self.calls.pop(index)
        try:
            arguments = json.loads(call["json"] or "{}")
        except json.JSONDecodeError:
            arguments = call["json"]  # cut off by the token limit; the agent reports it
        block = self._block({**call["block"], "input": arguments})
        if block["type"] == "text":
            if index:
                block["text"] = f"\n\n{block['text']}"
            start, delta = {**block, "text": ""}, {"type": "text_delta", "text": block["text"]}
        else:
            text = block["input"]
            text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
            start = {**block, "input": {}}
            delta = {"type": "input_json_delta", "partial_json": text}
        return [
            {"type": "content_block_start", "index": index, "content_block": start},
            {"type": "content_block_delta", "index": index, "delta": delta},
            {"type": "content_block_stop", "index": index},
        ]

    def _block(self, block: dict) -> dict:
        if block.get("type") == "text":
            return {**block, "text": self.review.show(block["text"])}
        if block.get("type") != "tool_use":
            return block
        name, arguments = block["name"], block.get("input")
        judged = self.guard.judge(block["id"], name, arguments, self.review)
        if judged.decision != "allow":
            self.stopped += 1
            return {"type": "text", "text": self.guard.explain(judged)}
        self.kept += 1
        return {**block, "input": self.guard.fill(name, arguments, judged, self.review)}

    def _stop(self, reason: str | None) -> dict:
        # With no call left to run, the agent must not wait for a result.
        done = reason == "tool_use" and self.stopped and not self.kept
        return {"stop_reason": "end_turn" if done else reason}


class ResponsesReply:
    """Checks a reply in OpenAI's Responses format, whole or event by event."""

    def __init__(self, guard: AgentGuard, review: AgentReview):
        self.guard, self.review = guard, review
        self.calls: set[int] = set()
        self.tails: dict[tuple, Tail] = {}

    def whole(self, body: dict) -> dict:
        return {**body, "output": [self._item(item) for item in body.get("output") or []]}

    def feed(self, event: dict) -> list[dict]:
        kind, index = event.get("type", ""), event.get("output_index")
        if kind == "response.output_item.added" and is_call(event["item"]):
            self.calls.add(index)
            return []
        if kind == "response.output_item.done" and is_call(event["item"]):
            self.calls.discard(index)
            return self.pieces(index, self._item(event["item"]))
        if index in self.calls:
            return []
        place = (index, event.get("content_index"))
        if kind == "response.output_text.delta":
            text = self.tails.setdefault(place, Tail(self.review)).feed(event["delta"])
            return [{**event, "delta": text}] if text else []
        restored = map_strings(event, self.review.show) if "output" in kind else event
        if kind == "response.output_text.done":
            rest = self.tails[place].flush() if place in self.tails else ""
            same = {k: event[k] for k in event if k not in ("text", "type")}
            last = {**same, "type": "response.output_text.delta", "delta": rest}
            return [last, restored] if rest else [restored]
        if isinstance(event.get("response"), dict) and event["response"].get("output"):
            return [{**event, "response": self.whole(event["response"])}]
        return [restored]

    @staticmethod
    def pieces(index: int, item: dict) -> list[dict]:
        at = {"output_index": index}
        part = {"item_id": item.get("id"), **at}
        middle, start = [], {**item, "status": "in_progress"}
        if item["type"] == "message":
            text = item["content"][0]["text"]
            start["content"] = []
            part["content_index"] = 0
            empty = {**item["content"][0], "text": ""}
            middle = [
                {"type": "response.content_part.added", **part, "part": empty},
                {"type": "response.output_text.delta", **part, "delta": text},
                {"type": "response.output_text.done", **part, "text": text},
                {"type": "response.content_part.done", **part, "part": item["content"][0]},
            ]
        elif item["type"] == "function_call":
            text, start["arguments"] = item["arguments"], ""
            name = "response.function_call_arguments"
            middle = [
                {"type": f"{name}.delta", **part, "delta": text},
                {"type": f"{name}.done", **part, "arguments": text},
            ]
        return [
            {"type": "response.output_item.added", **at, "item": start},
            *middle,
            {"type": "response.output_item.done", **at, "item": item},
        ]

    def _item(self, item: dict) -> dict:
        if not is_call(item):
            if item.get("type") == "message":
                return map_strings(item, self.review.show)
            return item
        name = full_name(item.get("name") or item["type"], item.get("namespace"))
        key = next((k for k in ("arguments", "input", "action", "operation") if k in item), None)
        arguments = item.get(key)
        if key == "arguments" and isinstance(arguments, str):
            with suppress(json.JSONDecodeError):  # judged as plain text
                arguments = json.loads(arguments or "{}")
        call_id = item.get("call_id") or item.get("id") or name
        judged = self.guard.judge(call_id, name, arguments, self.review)
        if judged.decision != "allow":
            text = {"type": "output_text", "text": self.guard.explain(judged), "annotations": []}
            return {
                "type": "message",
                "id": f"msg_kavach_{call_id}",
                "role": "assistant",
                "status": "completed",
                "content": [text],
            }
        if key is None:
            return item
        filled = self.guard.fill(name, arguments, judged, self.review)
        if key == "arguments" and not isinstance(filled, str):
            filled = json.dumps(filled, ensure_ascii=False)
        return {**item, key: filled}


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
