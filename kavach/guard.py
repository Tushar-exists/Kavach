import secrets
from collections.abc import Callable
from dataclasses import dataclass, field

from .classifier import screen
from .detect import detect
from .pii import Vault
from .policy import Policy, Rule

REFUSAL = "Sorry, I can't help with that request."


@dataclass
class Review:
    """Everything decided about one request, from the first check to the final reply."""

    body: dict
    vault: Vault
    canary: str = ""
    first_reply: bool = True
    fired: list[Rule] = field(default_factory=list)
    reply_masked: dict[str, int] = field(default_factory=dict)

    @property
    def blocked(self) -> bool:
        return any(rule.action == "block" for rule in self.fired)

    @property
    def action(self) -> str:
        actions = {rule.action for rule in self.fired}
        return next((a for a in ("block", "flag", "mask", "disclose") if a in actions), "allow")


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
        if self.policy.personal_data.restore:
            message = _map_text(message, review.vault.restore)
        return self._disclose(message, review)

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
