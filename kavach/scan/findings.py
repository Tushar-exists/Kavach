from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

RULES = yaml.safe_load(Path(__file__).with_name("rules.yaml").read_text(encoding="utf-8"))
SEVERITIES = ["low", "medium", "high", "critical"]


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    line: int
    rule: str
    detail: str  # never holds a key or an identity number, only what kind it was
    clauses: tuple[str, ...] = ()

    @property
    def severity(self) -> str:
        return RULES[self.rule]["severity"]


@dataclass(frozen=True, order=True)
class Component:
    """One entry in the AI bill of materials."""

    kind: str  # model, provider, framework, store or tool server
    name: str
    path: str
    line: int
    approved: bool | None = None  # only models are approved or not


@dataclass(frozen=True, order=True)
class Tool:
    """Something the code lets a model do."""

    name: str
    path: str
    line: int
    arguments: tuple[str, ...] = ()
    listed: bool = False  # a rule in the policy covers it


@dataclass
class Report:
    policy: str
    fail_on: str
    files: int
    findings: list[Finding] = field(default_factory=list)
    components: list[Component] = field(default_factory=list)
    tools: list[Tool] = field(default_factory=list)
    accepted: int = 0  # findings with a written reason beside the line
    unread: list[str] = field(default_factory=list)  # Python files with syntax errors

    def sort(self) -> None:
        self.findings.sort(key=lambda f: (-SEVERITIES.index(f.severity), f))

    @property
    def blocking(self) -> list[Finding]:
        limit = SEVERITIES.index(self.fail_on)
        return [f for f in self.findings if SEVERITIES.index(f.severity) >= limit]

    def as_dict(self) -> dict:
        return {
            "policy": self.policy,
            "fail_on": self.fail_on,
            "ready": not self.blocking,
            "files": self.files,
            "accepted": self.accepted,
            "unread": self.unread,
            "findings": [{**asdict(f), "severity": f.severity} for f in self.findings],
            "components": [asdict(c) for c in self.components],
            "tools": [asdict(t) for t in self.tools],
        }
