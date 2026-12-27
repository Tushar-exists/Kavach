import hashlib
from fnmatch import fnmatch
from functools import cached_property
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .commands import Risk
from .text import normalise
from .tools import Kind, ToolRule, Tools

FRAMEWORKS = yaml.safe_load(Path(__file__).with_name("frameworks.yaml").read_text(encoding="utf-8"))
RULE_IDS = {
    "injection": "KV-INJ-01",
    "jailbreak": "KV-JB-01",
    "data_extraction": "KV-DATA-01",
    "prompt_leak": "KV-LEAK-01",
    "personal_data": "KV-PII-01",
    "disclosure": "KV-AI-01",
    "limits": "KV-USE-01",
    "model": "KV-MODEL-01",
    "tools": "KV-TOOL-01",
}
# These come from the policy's own settings, so they hold whichever frameworks are chosen.
_ALWAYS_ON = {"limits", "model", "disclosure", "tools"}

Framework = Literal[
    "owasp-llm", "rbi-free-ai", "eu-ai-act", "dpdp", "nist-ai-rmf", "iso-42001", "rbi-mrm"
]
Attack = Literal["injection", "jailbreak", "data_extraction", "prompt_leak"]
Severity = Literal["low", "medium", "high", "critical"]


class Strict(BaseModel):
    # A typo must fail loudly, not silently switch a rule off.
    model_config = ConfigDict(extra="forbid")


class Rule(Strict):
    id: str
    check: str
    action: Literal["block", "deny", "hold", "flag", "mask", "disclose"]
    clauses: list[str] = []


class Models(Strict):
    allow: list[str] = ["*"]
    deny: list[str] = []

    def permits(self, model: str) -> bool:
        def listed(patterns: list[str]) -> bool:
            return any(fnmatch(model.lower(), pattern.lower()) for pattern in patterns)

        return listed(self.allow) and not listed(self.deny)


class PersonalData(Strict):
    mask: list[Kind] = ["aadhaar", "pan", "phone", "email", "card", "ssn", "iban", "otp"]
    restore: bool = True
    most_in_reply: int | None = Field(50, gt=0)  # different emails, phones and so on, for apps


class CustomRule(Strict):
    name: str
    phrases: list[str] = Field(min_length=1)
    action: Literal["block", "flag"] = "block"
    applies_to: Literal["request", "reply", "both"] = "both"

    @field_validator("phrases")
    @classmethod
    def has_words(cls, phrases: list[str]) -> list[str]:
        if not all(normalise(p) for p in phrases):
            raise ValueError("a phrase needs at least one word")
        return phrases

    def matches(self, text: str, side: Literal["request", "reply"]) -> bool:
        if self.applies_to not in (side, "both"):
            return False
        words = f" {normalise(text)} "
        return any(f" {normalise(phrase)} " in words for phrase in self.phrases)


class Coding(Strict):
    """Claude Code, Codex and other agents that work on a developer's machine."""

    mask: list[Kind] = ["secret", "aadhaar", "pan", "card", "ssn", "iban"]
    planted: Literal["remove", "ignore"] = "remove"  # orders found in what a tool read
    ask_before: list[Risk] = ["delete", "download", "send", "git", "data"]
    hold_commands: list[str] = []  # your own patterns, such as "npm publish"
    outside: Literal["ask", "allow"] = "ask"  # changing files that aren't in the project
    keep_copy: bool = True  # before a step that you allow and that can destroy something
    practice: bool = False  # now and then ask about a made-up command, to see that you notice
    edit_tools: list[str] = ["Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch*"]
    tools: Tools = Tools(
        default="allow", rules={"mcp__*send*": ToolRule(from_user=["to", "cc", "bcc", "recipient"])}
    )


class Spending(Strict):
    """A brake for agents and apps that run away."""

    daily_tokens: int | None = Field(None, gt=0)  # for each app and each agent's project
    same_step: int = Field(5, ge=2)  # this often in a row with the same result, and you're asked


class Role(Strict):
    """What some people or teams may use, by the name on their key."""

    keys: list[str] = Field(min_length=1)  # names, or patterns such as intern-*
    models: Models = Models()
    daily_tokens: int | None = Field(None, gt=0)
    deny_tools: list[str] = []


class Scan(Strict):
    fail_on: Severity = "high"
    ignore: list[str] = []  # paths, such as "tests/*"


class Policy(Strict):
    name: str
    frameworks: list[Framework] = []
    models: Models = Models()
    tools: Tools | None = None  # without it, calls pass, but never with personal data
    coding: Coding = Coding()
    custom_rules: list[CustomRule] = []
    attack_action: dict[Attack, Literal["block", "flag"]] = {}
    attack_threshold: float = Field(0.8, gt=0, le=1)
    personal_data: PersonalData = PersonalData()
    spending: Spending = Spending()
    roles: dict[str, Role] = {}
    scan: Scan = Scan()
    disclosure: str | None = None
    max_input_chars: int = Field(24000, gt=0)
    max_output_tokens: int = Field(1024, gt=0)
    version: str = ""

    def role_of(self, key: str) -> Role | None:
        """The first role that fits. With roles set, a key without one gets the usual rules."""
        fitting = (r for r in self.roles.values() if any(fnmatch(key, k) for k in r.keys))
        return next(fitting, None) if key else None

    def clauses(self, check: str) -> list[str]:
        chosen = [FRAMEWORKS[f]["clauses"] for f in dict.fromkeys(self.frameworks)]
        return [clauses[check] for clauses in chosen if check in clauses]

    @cached_property
    def _rules(self) -> dict[str, Rule]:
        rules = {}
        for check, rule_id in RULE_IDS.items():
            clauses = self.clauses(check)
            if clauses or check in _ALWAYS_ON:
                default = {"personal_data": "mask", "disclosure": "disclose"}.get(check, "block")
                action = self.attack_action.get(check, default)
                rules[check] = Rule(id=rule_id, check=check, action=action, clauses=clauses)
        return rules

    def rule_for(self, check: str) -> Rule | None:
        return self._rules.get(check)

    def custom_hits(self, text: str, side: Literal["request", "reply"]) -> list[Rule]:
        return [
            Rule(id=f"KV-OWN-{n:02}", check="custom", action=rule.action, clauses=[rule.name])
            for n, rule in enumerate(self.custom_rules, 1)
            if rule.matches(text, side)
        ]


def parse_policy(raw: bytes) -> Policy:
    policy = Policy.model_validate(yaml.safe_load(raw))
    policy.version = hashlib.sha256(raw).hexdigest()[:12]
    return policy


def approved(rules: Path) -> Path:
    """The copy of the rules that a person last agreed to."""
    return rules.with_name("policy.approved.yaml")


def load_policy(path: str | Path = "policy.yaml") -> Policy:
    return parse_policy(Path(path).read_bytes())
