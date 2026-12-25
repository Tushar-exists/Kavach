import hashlib
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

Check = Literal[
    "injection", "jailbreak", "data_extraction", "prompt_leak", "personal_data", "limits"
]
Kind = Literal["aadhaar", "pan", "phone", "email", "card"]


class Strict(BaseModel):
    # A typo must fail loudly, not silently switch a rule off.
    model_config = ConfigDict(extra="forbid")


class PersonalData(Strict):
    mask: list[Kind] = Field(default_factory=list)
    restore: bool = True


class Rule(Strict):
    id: str
    check: Check
    action: Literal["block", "flag", "mask"]
    clauses: list[str] = Field(default_factory=list)


class Policy(Strict):
    name: str
    models: list[str] = ["*"]
    max_input_chars: int = Field(24000, gt=0)
    max_output_tokens: int = Field(1024, gt=0)
    attack_threshold: float = Field(0.8, gt=0, le=1)
    personal_data: PersonalData = PersonalData()
    rules: list[Rule]
    version: str = ""

    @field_validator("rules")
    @classmethod
    def sensible_rules(cls, rules):
        checks = [r.check for r in rules]
        if len(set(checks)) != len(checks):
            raise ValueError("each check may appear in one rule only")
        for r in rules:
            if r.action == "mask" and r.check != "personal_data":
                raise ValueError(f"{r.id}: only personal_data can be masked")
        return rules

    def rule_for(self, check: str) -> Rule | None:
        return next((r for r in self.rules if r.check == check), None)


def load_policy(path: str | Path = "policy.yaml") -> Policy:
    raw = Path(path).read_bytes()
    policy = Policy.model_validate(yaml.safe_load(raw))
    policy.version = hashlib.sha256(raw).hexdigest()[:12]
    return policy
