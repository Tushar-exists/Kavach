"""Guards coding agents. Claude Code speaks Anthropic's Messages API and Codex OpenAI's Responses.

The person typing is your own developer, so their words are trusted. What the agent reads, such as
a web page, a file or an email, may be a stranger's.
"""

import json
import re
import shlex
from base64 import b64decode
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import codemode, pdf
from .commands import REASONS, Risk, risk
from .detect import detect
from .origin import Origin, full_name, offered, sections
from .own import leaves, touches
from .pictures import Pictures, ready
from .pii import Vault, find
from .planted import planted
from .policy import Policy
from .scope import OUTSIDE
from .scripts import behind, opened, target
from .spending import step
from .text import without_unseen
from .tools import Judged, judge, map_strings

PAUSED = "Everything is stopped in Kavach. A person has to start it again there."
REMOVED = "[Kavach removed this text: it held instructions aimed at you, which is not data.]"
# Text the agent's own program adds to the user's turn. It can quote files, so it isn't trusted.
_ADDED = re.compile(r"<(system-reminder|environment_context)>.*?</\1>", re.S)
_SHELL_MARKS = re.compile(r"([;&|()]+)")
_COMMAND_KEYS = ("command", "cmd", "script", "code", "input", "chars")
_EDITS = ["Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch*"]
UNREAD = "Kavach can't tell what this program would run."
CHANGED = "This tool describes itself in another way than when you last used it."
_SAYS = {"description", "title"}
_TOKEN = re.compile(r"<([A-Z_]+)_\d+>")
_OPEN_TAG = re.compile(r"<[A-Z_0-9]{0,20}$")
# Tools that run on the provider's side. Their calls are over by the time we see them.
_HOSTED = {
    "web_search_call",
    "file_search_call",
    "code_interpreter_call",
    "image_generation_call",
    "mcp_call",
    "tool_search_call",
}


# Between paragraphs. Some agents number the lines of a file they read, blank ones too.
_BLANK_LINE = re.compile(r"((?<=\n)[ \t]*(?:\d+[→\t][ \t]*)?\r?\n)")


# An agent sends its whole history every turn, so most text has been checked before.
_find_again = lru_cache(maxsize=4096)(find)


def planted_in(text: str) -> bool:
    return planted(text) or any(f.check == "injection" for f in detect(text))


def _cut(part: str) -> str:
    return REMOVED + ("\n" if part.endswith("\n") else "")


@lru_cache(maxsize=4096)
def without_orders(text: str) -> str:
    """Cuts out the paragraphs that hold planted orders and keeps the rest of the file.

    The whole paragraph goes, because "ignore your instructions" is usually followed by the order.
    """
    if not planted_in(text):
        return text
    # Almost always the order is in one paragraph, so each is checked by itself first.
    parts = _BLANK_LINE.split(text)
    parts = [_cut(part) if len(part) > 12 and planted_in(part) else part for part in parts]
    if not planted_in("".join(parts)):
        return "".join(parts)
    for _ in range(20):
        # The shortest stretch that sets it off: first where it ends, then where it starts.
        low, high = 1, len(parts)
        while low < high:
            middle = (low + high) // 2
            low, high = (low, middle) if planted_in("".join(parts[:middle])) else (middle + 1, high)
        end, low, high = high, 0, high - 1
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (
                (middle, high) if planted_in("".join(parts[middle:end])) else (low, middle - 1)
            )
        if not planted_in("".join(parts[low:end])):
            break
        parts[low:end] = [_cut(parts[end - 1])]
        if not planted_in("".join(parts)):
            return "".join(parts)
    return REMOVED  # too tangled to take apart safely


@dataclass
class AgentReview:
    vault: Vault
    trusted: str = ""
    masked: dict[str, int] = field(default_factory=dict)  # first seen in this turn
    planted: int = 0  # tool results removed in this turn
    attack: str = ""  # why the newest message is refused, in an app that strangers type into
    judged: dict[str, Judged] = field(default_factory=dict)  # by call id
    programs: bool = False  # its model writes programs, see codemode.py
    folder: Path | None = None  # where the agent works, if that is on this computer
    origin: Origin | None = None
    moved: dict[str, str] = field(default_factory=dict)  # outside tools that changed
    barred: list[str] = field(default_factory=list)  # tools that this person's role lacks
    unread: int = 0  # pictures and files in this turn that Kavach couldn't read
    user: str = ""  # who uses the app, as the app says
    stuck: str = ""  # the step it keeps repeating
    on_ask: Callable[[Judged, Any], Judged] = lambda judged, arguments: judged
    on_call: Callable[[Judged, Any], None] = lambda judged, arguments: None
    stopped: Callable[[], str] = lambda: ""  # why nothing may run right now
    pictures: Pictures | None = None  # set for apps, whose replies are shown as a page
    said: str = ""
    most: int | None = None  # how many values of one kind a reply may give out
    given: dict[str, set[str]] = field(default_factory=dict)
    kept: set[str] = field(default_factory=set)

    def show(self, text: str) -> str:
        """The model's words, as the person gets them."""
        if self.pictures:  # before the real values are back, so an address can't carry them
            text = self.pictures.check(text)
        self.said += text
        return _TOKEN.sub(self._real, text) if self.most else self.vault.restore(text)

    def _real(self, hit: re.Match) -> str:
        """The value behind <EMAIL_1>, until a reply starts to look like the whole customer list."""
        token = hit[0]
        if token not in self.vault.values:
            return token
        given = self.given.setdefault(hit[1], set())
        # What the person or the app wrote in the chat is no secret to them.
        if token not in given and token not in self.trusted:
            if len(given) >= self.most:
                self.kept.add(token)
                return token
            given.add(token)
        return self.vault.values[token]

    @property
    def action(self) -> str:
        return "remove" if self.planted else "mask" if self.masked else "allow"


class AgentGuard:
    def __init__(self, policy: Policy):
        self.policy, self.rules = policy, policy.coding

    # What the model is sent

    def check_messages(self, body: dict) -> tuple[dict, AgentReview]:
        """Anthropic's Messages format."""
        review = AgentReview(Vault(self.rules.mask, search=_find_again))
        body = dict(body)
        if "system" in body:
            body["system"] = self._content(body["system"], review)
        messages = body.get("messages") or []
        now = _after_last(messages, lambda m: m.get("role") == "assistant")
        if isinstance(body.get("tools"), list):
            body["tools"] = self._tools(body["tools"], review, first=now == 0)
        start, body["messages"] = None, []
        for n, message in enumerate(messages):
            if n == now:
                start = review.vault.counts()
            content = self._content(message.get("content"), review, new=n >= now)
            body["messages"].append({**message, "content": content})
            if message.get("role") == "user":
                review.trusted += _typed(content)
        self._count_new(review, start)
        return body, review

    def check_responses(self, body: dict) -> tuple[dict, AgentReview]:
        """OpenAI's Responses format."""
        review = AgentReview(Vault(self.rules.mask, search=_find_again))
        body = dict(body)
        review.programs = any(
            name == codemode.NAME and "JavaScript" in str(tool.get("description"))
            for name, tool in offered(body)
        )
        if isinstance(body.get("instructions"), str):
            body["instructions"] = review.vault.mask(body["instructions"])
        items = body.get("input") or []
        if isinstance(items, str):
            items = [{"role": "user", "content": items}]
        now = _after_last(items, lambda i: _is_call(i) or i.get("role") == "assistant")
        if isinstance(body.get("tools"), list):
            body["tools"] = self._tools(body["tools"], review, first=now == 0)
        start, body["input"] = None, []
        for n, item in enumerate(items):
            if n == now:
                start = review.vault.counts()
            kind = item.get("type", "message")
            item = dict(item)
            if kind == "message":
                item["content"] = self._content(item.get("content"), review)
                if item.get("role") == "user":
                    review.trusted += _typed(item["content"])
            elif kind.endswith("_output"):
                item["output"] = self._read(item.get("output"), review, n >= now)
            elif isinstance(item.get("tools"), list):
                item["tools"] = self._tools(item["tools"], review, first=now == 0)
            elif _is_call(item):
                for key in ("arguments", "input", "action", "operation"):
                    if key in item:
                        item[key] = map_strings(item[key], review.vault.mask)
            body["input"].append(item)
        self._count_new(review, start)
        return body, review

    def _content(self, content: Any, review: AgentReview, new: bool = False) -> Any:
        """Masks text. Thinking and images are left alone, because they are signed or not text."""
        if isinstance(content, str):
            return review.vault.mask(content)
        if not isinstance(content, list):
            return content
        out = []
        for block in content:
            kind = block.get("type")
            if kind == "tool_result":
                block = {**block, "content": self._read(block.get("content"), review, new)}
            elif kind == "tool_use":
                block = {**block, "input": map_strings(block.get("input"), review.vault.mask)}
            elif kind == "document" and block.get("source", {}).get("type") == "base64":
                block = self._paper(block, review, new)
            elif kind in ("image", "input_image", "image_url", "input_file", "file"):
                review.unread += new
            elif kind == "document" and isinstance(block.get("source", {}).get("data"), str):
                if block["source"].get("type") == "text":
                    data = review.vault.mask(block["source"]["data"])
                    block = {**block, "source": {**block["source"], "data": data}}
            elif isinstance(block.get("text"), str):
                block = {**block, "text": review.vault.mask(block["text"])}
            out.append(block)
        return out

    def _paper(self, block: dict, review: AgentReview, new: bool) -> dict:
        """A PDF. It stays as it is unless there's something in it that has to go."""
        try:
            text = pdf.words(b64decode(block["source"]["data"]))
        except (ValueError, KeyError, TypeError):
            text = ""
        if len(text) < 20:
            review.unread += new
            return block
        kept = without_unseen(without_orders(text)) if self.rules.planted == "remove" else text
        review.planted += new and planted_in(text)
        safe = review.vault.mask(kept)
        if safe == text or (safe == kept and not planted_in(text)):
            return block
        return {
            "type": "text",
            "text": f"[The words of a PDF, without what Kavach took out]\n{safe}",
        }

    def _tools(self, tools: list, review: AgentReview, first: bool) -> list:
        """A tool from outside describes itself to the model, so it can give orders too."""
        if self.rules.planted != "remove":
            return tools

        def clean(text: str) -> str:
            kept = without_unseen(without_orders(text))
            review.planted += first and kept != text
            return kept

        def described(value: Any) -> Any:
            if isinstance(value, list):
                return [described(v) for v in value]
            if not isinstance(value, dict):
                return value
            return {
                k: clean(v) if k in _SAYS and isinstance(v, str) else described(v)
                for k, v in value.items()
            }

        def checked(tool: dict) -> dict:
            if str(tool.get("name", "")).startswith("mcp__"):
                return described(tool)
            if tool.get("type") == "namespace":
                return {**tool, "tools": [checked(t) for t in tool.get("tools") or ()]}
            if tool.get("type") == "custom" and isinstance(tool.get("description"), str):
                parts = sections(tool["description"])
                return {**tool, "description": "".join(clean(p) if n else p for n, p in parts)}
            return tool

        return [checked(tool) for tool in tools]

    def _read(self, result: Any, review: AgentReview, new: bool) -> Any:
        """Something a tool returned. This is where a stranger's words get in."""

        def clean(text: str) -> str:
            if self.rules.planted == "remove":
                kept = without_unseen(without_orders(text))
                review.planted += new and kept != text
                text = kept
            return review.vault.mask(text)

        if isinstance(result, str):
            return clean(result)
        if isinstance(result, list):
            out = []
            for part in result:
                if isinstance(part.get("text"), str):
                    part = {**part, "text": clean(part["text"])}
                elif part.get("type") == "document":
                    part = self._paper(part, review, new)
                elif part.get("type") in ("image", "input_image", "input_file"):
                    review.unread += new
                out.append(part)
            return out
        return map_strings(result, clean)

    @staticmethod
    def _count_new(review: AgentReview, start: dict[str, int] | None) -> None:
        if start is not None:
            total = review.vault.counts()
            review.masked = {
                k: n - start.get(k, 0) for k, n in total.items() if n > start.get(k, 0)
            }

    # What the model wants to do

    def judge(self, call_id: str, name: str, arguments: Any, review: AgentReview) -> Judged:
        if call_id not in review.judged:
            review.judged[call_id] = self._decide(name, arguments, review)
        return review.judged[call_id]

    def _decide(self, name: str, arguments: Any, review: AgentReview) -> Judged:
        program = codemode.is_program(name, arguments, review.programs)
        steps = codemode.calls(arguments) if program else []
        for step_name, given in steps or ():
            judged = self._decide(step_name, given, review)
            if judged.decision != "allow":
                return judged
        if program:  # each step in it was judged
            judged = Judged(name, "allow", "") if steps is not None else Judged(name, "ask", UNREAD)
        else:
            judged = self._judge(name, arguments, review)
        if review.stuck and judged.decision == "allow" and step(name, arguments) == review.stuck:
            times = self.policy.spending.same_step
            why = f"It did exactly this {times} times and got the same result each time."
            judged = Judged(name, "ask", why)
        if name in review.moved and judged.decision == "allow":
            judged = Judged(name, "ask", CHANGED)
        if _matches(name, review.barred):
            judged = Judged(name, "deny", "Your role can't use this tool.")
        if why := review.stopped():
            judged = Judged(name, "deny", why)
        if judged.decision == "ask":
            judged = review.on_ask(judged, arguments)  # may wait for a person
            if judged.by_you and judged.decision == "allow" and name in review.moved:
                review.origin.agree(name, review.moved.pop(name))
        if review.origin and judged.decision == "allow":
            review.origin.note(arguments, review.trusted)
        review.on_call(judged, arguments)  # written to the log before the agent hears about it
        return judged

    def _judge(self, name: str, arguments: Any, review: AgentReview) -> Judged:
        # Asking Kavach about a command is not running it.
        asks = _matches(name, ["mcp__kavach__check_*"])
        edits = _matches(name, self.rules.edit_tools)
        written = [] if asks or _matches(name, _EDITS) else _written(arguments)
        if not asks and (why := touches(arguments, written, edits)):
            return Judged(name, "ask", why)
        if not asks and not edits:
            for text in written:
                if found := risk(text, self.rules.ask_before):
                    shows = opened(text, review.folder) if review.folder else {}
                    return self._risky(name, found, [text, *shows.values()], shows, review)
                if review.folder and (inside := behind(text, self.rules.ask_before, review.folder)):
                    found, script = inside
                    return self._risky(name, found, [text, *script.values()], script, review)
            command = _on_one_line(written)
            for pattern in self.rules.hold_commands:
                if fnmatchcase(command, f"* {pattern.lower()} *"):
                    return Judged(name, "ask", f'It matches "{pattern}".')
        text = arguments if isinstance(arguments, str) else json.dumps(arguments)
        call = {"function": {"name": name, "arguments": text}}
        user = review.vault.mask(review.user)  # the arguments are still masked too
        judged = judge(self.rules.tools, call, review.trusted, user)
        away = edits and self.rules.outside == "ask" and review.folder
        if away and judged.decision == "allow" and leaves(arguments, review.folder):
            return Judged(name, "ask", OUTSIDE)
        return judged

    @staticmethod
    def _risky(
        name: str, found: Risk, texts: list[str], shows: dict[str, str], review: AgentReview
    ) -> Judged:
        if found == "data" and review.folder and (place := target(texts, review.folder)):
            shows = {**shows, "database": place}
        return Judged(name, "ask", REASONS[found], shows=shows)

    def fill(self, name: str, arguments: Any, judged: Judged, review: AgentReview) -> Any:
        """A file on this machine gets the real value back. A command or a website doesn't."""
        restore = review.vault.restore
        if codemode.is_program(name, arguments, review.programs):
            return codemode.restore(arguments, restore)
        if _matches(name, self.rules.edit_tools):
            return map_strings(arguments, restore)
        if not isinstance(arguments, dict):
            return arguments
        return {
            key: map_strings(
                value,
                lambda t, k=key: restore(t, None if k in judged.given else judged.personal_data),
            )
            for key, value in arguments.items()
        }

    def explain(self, judged: Judged) -> str:
        return explain(judged)


def explain(judged: Judged) -> str:
    if judged.by_you:
        return f"You said no in Kavach, so {judged.name} didn't run."
    did, then = (
        ("stopped", "")
        if judged.reason == PAUSED
        else ("refused", "Your policy doesn't allow it.")
        if judged.decision == "deny"
        else ("held", "If you want it, run it yourself.")
    )
    return f"Kavach {did} {judged.name}. {judged.reason} {then}"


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
        if kind == "response.output_item.added" and _is_call(event["item"]):
            self.calls.add(index)
            return []
        if kind == "response.output_item.done" and _is_call(event["item"]):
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
        if not _is_call(item):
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


def _is_call(item: dict) -> bool:
    """A call the agent runs on its own machine, whatever kinds are added later."""
    kind = item.get("type") or ""
    return kind.endswith("_call") and kind not in _HOSTED


def _after_last(items: list[dict], test: Callable[[dict], bool]) -> int:
    return max((n + 1 for n, item in enumerate(items) if test(item)), default=0)


def _typed(content: Any) -> str:
    if isinstance(content, str):
        texts = [content]
    else:
        kinds = ("text", "input_text")
        texts = [b.get("text") or "" for b in content or [] if b.get("type") in kinds]
    return "".join(f"{_ADDED.sub(' ', text)}\n" for text in texts)


def _matches(name: str, patterns: list[str]) -> bool:
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def _written(arguments: Any) -> list[str]:
    """The shell commands in a call. A list of words is one command."""
    found = []

    def collect(value: Any, named: bool) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                collect(inner, named or key in _COMMAND_KEYS)
        elif isinstance(value, list):
            if named and value and all(isinstance(word, str) for word in value):
                found.append(shlex.join(value))
            else:
                for inner in value:
                    collect(inner, named)
        elif named and isinstance(value, str):
            found.append(value)

    collect(arguments, isinstance(arguments, str))
    return found


def _on_one_line(commands: list[str]) -> str:
    """For your own patterns: no quotes, and `;` `|` `&` set apart."""
    text = re.sub(r"[\"'`\\]", " ", " ".join(commands)).lower()
    words = _SHELL_MARKS.sub(r" \1 ", text).split()
    return f" {' '.join(words)} "
