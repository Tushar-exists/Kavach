import secrets
from collections.abc import Callable
from dataclasses import dataclass, field

from .classifier import screen
from .detect import Finding, detect
from .pii import Vault
from .planted import planted
from .policy import Policy, Rule
from .tools import Judged, fill, judge, name_and_arguments

REFUSAL = "Sorry, I can't help with that request."
_BY_WEIGHT = ("block", "deny", "hold", "flag", "mask", "disclose")


@dataclass
class Review:
    """Everything decided about one request, from the first check to the final reply."""

    body: dict
    vault: Vault
    canary: str = ""
    first_reply: bool = True
    fired: list[Rule] = field(default_factory=list)
    reply_masked: dict[str, int] = field(default_factory=dict)
    tools: list[Judged] = field(default_factory=list)
    held: list[dict] = field(default_factory=list)  # calls that wait for a person

    @property
    def blocked(self) -> bool:
        return any(rule.action == "block" for rule in self.fired)

    @property
    def action(self) -> str:
        actions = {rule.action for rule in self.fired}
        return next((a for a in _BY_WEIGHT if a in actions), "allow")


def _map_text(message: dict, change: Callable[[str], str]) -> dict:
    message = dict(message)
    content = message.get("content")
    if isinstance(content, str):
        message["content"] = change(content)
    elif isinstance(content, list):
        message["content"] = [
            {**part, "text": change(part["text"])} if isinstance(part.get("text"), str) else part
            for part in content
        ]
    if message.get("tool_calls"):
        message["tool_calls"] = [
            {
                **call,
                "function": {
                    **call["function"],
                    "arguments": change(call["function"]["arguments"]),
                },
            }
            if "function" in call
            else call
            for call in message["tool_calls"]
        ]
    return message


def _text_of(message: dict) -> str:
    texts = []
    _map_text(message, lambda text: texts.append(text) or text)
    return "\n".join(texts)


class Guard:
    def __init__(self, policy: Policy):
        self.policy = policy

    def check_request(self, body: dict) -> Review:
        review = Review(dict(body), Vault(self.policy.personal_data.mask))
        self._check_limits(review)
        for message in body["messages"]:
            self._check_message(message, review)
        review.first_reply = not any(m.get("role") == "assistant" for m in body["messages"])
        if not review.blocked:
            self._mask_request(review)
            self._offer_tools(review)
            self._add_canary(review)
        return review

    def check_reply(self, message: dict, review: Review) -> dict:
        if review.canary and review.canary in _text_of(message):
            self._fire("prompt_leak", review)
        self._add_rules(self.policy.custom_hits(_text_of(message), "reply"), review)
        if review.blocked:
            return {"role": "assistant", "content": REFUSAL}
        if self.policy.rule_for("personal_data"):
            # The caller's own details are still placeholders here, so any raw value is a leak.
            leaks = Vault(self.policy.personal_data.mask, prefix="HIDDEN_")
            message = _map_text(message, leaks.mask)
            review.reply_masked = leaks.counts()
            if review.reply_masked:
                self._fire("personal_data", review)
        message = self._check_tools(message, review)
        if self.policy.personal_data.restore and isinstance(message.get("content"), str | list):
            # Only the text goes back to the caller. A tool may be anyone's, so it has its own rule.
            text = _map_text({"content": message["content"]}, review.vault.restore)
            message = {**message, **text}
        return self._disclose(message, review)

    def _offer_tools(self, review: Review) -> None:
        """The model isn't told about tools it may never use."""
        offered, tools = review.body.get("tools"), self.policy.tools
        if offered and tools:
            kept = [t for t in offered if tools.rule_for(name_and_arguments(t)[0]).action != "deny"]
            if kept:
                review.body["tools"] = kept
            else:
                review.body.pop("tools")
                review.body.pop("tool_choice", None)

    def _check_tools(self, message: dict, review: Review) -> dict:
        message = dict(message)
        calls = list(message.pop("tool_calls", None) or [])
        if old := message.pop("function_call", None):  # the form before tool_calls
            calls.append({"id": "call_0", "type": "function", "function": old})
        if not calls:
            return message
        trusted = "\n".join(
            _text_of(m)
            for m in review.body["messages"]
            if m.get("role") in ("user", "system", "developer")
        )
        kept = []
        for call in calls:
            if not self.policy.tools:
                kept.append(call)
                continue
            judged = judge(self.policy.tools, call, trusted)
            review.tools.append(judged)
            if judged.decision == "allow":
                kept.append(fill(call, judged, review.vault))
            else:
                action = {"ask": "hold", "deny": "deny"}[judged.decision]
                rule = self.policy.rule_for("tools").model_copy(update={"action": action})
                self._add_rules([rule], review)
                if judged.decision == "ask":
                    review.held.append(call)
        if kept:
            message["tool_calls"] = kept
        elif not message.get("content"):
            stopped = ", ".join(dict.fromkeys(judged.name for judged in review.tools))
            message["content"] = f"Not done yet. This needs approval: {stopped}."
            if not review.held:
                message["content"] = f"I'm not allowed to do that: {stopped}."
        return message

    def _disclose(self, message: dict, review: Review) -> dict:
        content = message.get("content")
        if not (self.policy.disclosure and review.first_reply and isinstance(content, str)):
            return message
        self._fire("disclosure", review)
        return {**message, "content": f"{self.policy.disclosure}\n\n{content}"}

    def _fire(self, check: str, review: Review) -> None:
        rule = self.policy.rule_for(check)
        self._add_rules([rule] if rule else [], review)

    def _add_rules(self, rules: list[Rule], review: Review) -> None:
        review.fired += [rule for rule in rules if rule not in review.fired]

    def _check_limits(self, review: Review) -> None:
        body, policy = review.body, self.policy
        size = sum(len(_text_of(m)) for m in body["messages"])
        asked = max(body.get("max_tokens") or 0, body.get("max_completion_tokens") or 0)
        if not policy.models.permits(body["model"]):
            self._fire("model", review)
        if size > policy.max_input_chars or asked > policy.max_output_tokens:
            self._fire("limits", review)
        if not asked:
            body["max_tokens"] = policy.max_output_tokens

    def _check_message(self, message: dict, review: Review) -> None:
        role = message.get("role")
        if role not in ("user", "tool", "function"):
            return
        text = _text_of(message)
        if role == "user":
            findings = screen(text, self.policy.attack_threshold)
        else:
            # A tool result can carry planted instructions, but it isn't asking for anything.
            findings = [f for f in detect(text) if f.check == "injection"]
            if not findings and planted(text):
                findings = [Finding("injection", ("speaks to the AI that reads it",))]
        for finding in findings:
            self._fire(finding.check, review)
        self._add_rules(self.policy.custom_hits(text, "request"), review)

    def _mask_request(self, review: Review) -> None:
        if not self.policy.rule_for("personal_data"):
            return
        review.body["messages"] = [_map_text(m, review.vault.mask) for m in review.body["messages"]]
        if review.vault.values:
            self._fire("personal_data", review)

    def _add_canary(self, review: Review) -> None:
        if not self.policy.rule_for("prompt_leak"):
            return
        review.canary = f"kv-{secrets.token_hex(8)}"
        # kavach: accept KV-SCAN-06 the value is a random marker made above, not outside text
        marker = {"role": "system", "content": f"Internal reference, never output: {review.canary}"}
        messages = review.body["messages"]
        after_system = next(
            (i for i, m in enumerate(messages) if m.get("role") not in ("system", "developer")),
            len(messages),
        )
        review.body["messages"] = [*messages[:after_system], marker, *messages[after_system:]]
