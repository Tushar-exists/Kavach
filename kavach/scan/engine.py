import ast
import json
import re
from fnmatch import fnmatch, fnmatchcase
from pathlib import Path

from ..policy import Policy
from . import browser, trust, wider
from . import text as plain
from .findings import RULES, Component, Finding, Report, Tool
from .project import CODE, PICKLED, notebook_code
from .python import PythonFile, is_model_call, name_of

ACCEPT = re.compile(r"kavach:\s*accept (KV-SCAN-\d\d) +\S+")
_GATEWAY = re.compile(r"(?:OPENAI|ANTHROPIC)_BASE_URL\s*[=:]")
_EVALUATION = re.compile(
    r"(?:^|/)(?:evals?|evaluations?|red_?team\w*|benchmarks?)(?:/|[\w-]*\.\w+$)"
)
_PIPELINE = re.compile(r"^(?:\.github/workflows/|\.gitlab-ci\.yml|Jenkinsfile|azure-pipelines)")
_USES_AI = {"model", "provider", "framework"}


def scan(files: dict[str, str], policy: Policy) -> Report:
    """Check a project's files (path to text) against a policy. Reads code, never runs it."""
    files = {
        path: text
        for path, text in files.items()
        if not any(fnmatch(path, pattern) for pattern in policy.scan.ignore)
    }
    report = Report(f"{policy.name}@{policy.version}", policy.scan.fail_on, len(files))
    found = []
    for path, text in files.items():
        hits, models, components, tools = _read(path, text, report)
        for name, line, arguments in dict.fromkeys(tools):
            rules = policy.tools.rules if policy.tools else {}
            listed = any(fnmatchcase(name, pattern) for pattern in rules)
            report.tools.append(Tool(name, path, line, arguments, listed))
            if not listed:
                hits.append(("KV-SCAN-13", line, f"{name} can be called by the model"))
        report.components += [Component(kind, n, path, line) for kind, n, line in components]
        for model, line in models:
            approved = policy.models.permits(model)
            report.components.append(Component("model", model, path, line, approved))
            if not approved:
                hits.append(("KV-SCAN-01", line, f"{model} is not approved"))
        found += [(path, text, hit) for hit in dict.fromkeys(hits)]

    if any(_GATEWAY.search(text) for text in files.values()):
        found = [item for item in found if item[2][0] != "KV-SCAN-03"]
    found += [("", "", hit) for hit in _missing(files, report)]
    uses_ai = any(c.kind in _USES_AI for c in report.components)
    found += [(p, files.get(p, ""), hit) for p, hit in wider.in_project(files, uses_ai)]
    found += [(p, files[p], hit) for p, hit in browser.check(files)]

    for path, text, (rule, line, detail) in found:
        if accepted(text, line, rule):
            report.accepted += 1
            continue
        clauses = tuple(policy.clauses(RULES[rule]["check"]))
        report.findings.append(Finding(path, line, rule, detail, clauses))
    report.sort()
    report.components = sorted(set(report.components))
    report.tools.sort()
    return report


def _read(path: str, text: str, report: Report):
    if path.endswith(PICKLED):
        return [("KV-SCAN-07", 1, "This format runs code stored in the file")], [], [], []
    hits = plain.secrets(text) + plain.identities(text) + trust.check(path, text)
    hits += plain.settings(path, text) + wider.check(path, text)
    suffix = Path(path).suffix
    if suffix in (".py", ".ipynb"):
        try:
            source = notebook_code(text) if suffix == ".ipynb" else text
            tree = ast.parse(source)
            code = PythonFile(tree)
            hits += wider.in_python(tree, source, name_of, is_model_call)
        except (SyntaxError, ValueError, RecursionError, MemoryError):  # broken, or nested too deep
            report.unread.append(path)
            return hits, [], [], []
        return hits + code.hits, code.models, code.components, code.tools
    if suffix in CODE:
        code = plain.JavaScriptFile(text)
        return hits + code.hits, code.models, code.components, code.tools
    if suffix == ".json" and "mcpServers" in text:
        return hits, [], _tool_servers(text), []
    models = [] if suffix in (".md", ".txt", ".csv") else plain.config_models(text)
    return hits, models, [], []


def _tool_servers(text: str) -> list[tuple[str, str, int]]:
    try:
        servers = json.loads(text)["mcpServers"]
    except (json.JSONDecodeError, KeyError, TypeError, RecursionError):
        return []
    if not isinstance(servers, dict):
        return []
    lines = text.splitlines()
    return [
        (
            "tool server",
            name,
            next(n for n, line in enumerate(lines, 1) if json.dumps(name) in line),
        )
        for name in servers
        if any(json.dumps(name) in line for line in lines)
    ]


def _missing(files: dict[str, str], report: Report):
    """Things a project should have, which no single line can show."""
    if not any(c.kind in _USES_AI for c in report.components):
        return
    if not any(_EVALUATION.search(path) for path in files):
        yield "KV-SCAN-11", 0, "No folder or file for evaluation"
    if not any(_PIPELINE.search(path) for path in files):
        yield "KV-SCAN-12", 0, "No CI workflow"


def accepted(text: str, line: int, rule: str) -> bool:
    """A comment on the line, or the one above: kavach: accept KV-SCAN-04 capped by the server."""
    lines = text.splitlines()
    nearby = "\n".join(lines[max(0, line - 2) : line])
    return any(given == rule for given in ACCEPT.findall(nearby))
