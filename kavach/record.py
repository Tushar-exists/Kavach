"""The governance record of one project: what was checked, what people decided, and who signed.

It is a plain file in the project, so it travels with the code and shows up in reviews. Code can
check a lot, but not whether a use of AI is fair or wise. Those questions are for people, and only
a person can sign: the window's key is needed, and the seal shows if the file was changed by hand.
"""

import hashlib
import hmac
import json
import secrets
from dataclasses import asdict
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from . import drift
from .apps import slug
from .drift import now as _now
from .policy import FRAMEWORKS, Policy
from .scan import RULES, Report, output, read_project, scan

FILE = "kavach-record.json"
FINE = ("held", "ok")
OLD = 30  # days after which a test says little, because a model can change and keep its name
QUESTIONS = [
    {
        "id": "purpose",
        "ask": "What is this AI for, and what must it not be used for?",
        "check": "documentation",
    },
    {"id": "owner", "ask": "Who is responsible for it?", "check": "oversight"},
    {
        "id": "affected",
        "ask": "Whose life can it affect, and what is the worst it could do to them?",
        "check": "impact",
    },
    {
        "id": "tier",
        "ask": "Is its risk low, medium or high, and when will you look at it again?",
        "hint": "Think of how much harm it can do, and how much it does on its own.",
        "check": "impact",
    },
    {
        "id": "high_stakes",
        "ask": "Does it help decide about jobs, loans, school, health, police or public services?",
        "hint": "If so, the EU AI Act may call it high-risk. Ask a lawyer.",
        "check": "impact",
    },
    {
        "id": "fairness",
        "ask": "Which groups could it treat unfairly, and how did you check?",
        "check": "impact",
    },
    {
        "id": "override",
        "ask": "Who can overrule it or switch it off, and how fast?",
        "check": "oversight",
    },
    {"id": "complaints", "ask": "Where can people complain about a mistake?", "check": "oversight"},
    {
        "id": "fallback",
        "ask": "What do you do when it breaks, or its maker changes the model?",
        "check": "continuity",
    },
    {
        "id": "second_look",
        "ask": "Who checked it who didn't build it?",
        "check": "evaluation",
    },
]


def load(folder: Path) -> dict:
    try:
        found = json.loads((folder / FILE).read_text("utf-8"))
    except (OSError, ValueError):
        found = {}
    found = found if isinstance(found, dict) else {}
    parts = {"answers": dict, "test": dict, "signed": dict}
    return {k: found[k] if isinstance(found.get(k), kind) else {} for k, kind in parts.items()}


def save(folder: Path, record: dict) -> None:
    text = json.dumps(record, ensure_ascii=False, indent=2)
    (folder / FILE).write_text(text + "\n", encoding="utf-8", newline="\n")


def answer(folder: Path, answers: dict[str, str]) -> None:
    record, known = load(folder), {q["id"] for q in QUESTIONS}
    record["answers"] = {k: str(v).strip()[:2000] for k, v in answers.items() if k in known}
    save(folder, record)


def tested(folder: Path, url: str, results: list) -> None:
    record = load(folder)
    good = {r["name"] for r in record["test"].get("results", []) if r["verdict"] in FINE}
    worse = [r.name for r in results if r.verdict == "got through" and r.name in good]
    found = [asdict(r) for r in results]
    record["test"] = {"url": url, "when": _now(), "results": found, "worse": worse}
    save(folder, record)


def fingerprint(folder: Path, report: Report, record: dict) -> str:
    """Changes when any file that Kavach reads does, or a model, an answer or a test result."""
    files = {p: text for p, text in read_project(folder).items() if p != FILE}
    seen = {
        "files": files,
        "findings": [(f.rule, f.path, f.detail) for f in report.findings],
        "components": sorted({(c.kind, c.name) for c in report.components}),
        "answers": record["answers"],
        "test": record["test"],
    }
    return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()


def _parts(folder: Path, record: dict) -> dict[str, str]:
    """A short mark for each thing that was signed, to say later what is different."""
    parts = {p: text for p, text in read_project(folder).items() if p != FILE}
    parts |= {"people's answers": record["answers"], "the test results": record["test"]}
    return {
        name: hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()[:12]
        for name, part in parts.items()
    }


def differs(folder: Path, record: dict) -> list[str]:
    before = record["signed"].get("parts")
    if not isinstance(before, dict):
        return []
    now = _parts(folder, record)
    return sorted(name for name in before.keys() | now.keys() if before.get(name) != now.get(name))


def _seal(home: Path, signed: dict) -> str:
    file = home / "sign.key"
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(secrets.token_hex(32), encoding="utf-8")
    text = json.dumps([signed.get(k, "") for k in ("name", "when", "note", "print")])
    return hmac.new(file.read_bytes(), text.encode(), hashlib.sha256).hexdigest()


def _age(when: str) -> int:
    try:
        then = datetime.strptime(when, "%Y-%m-%d %H:%M UTC").replace(tzinfo=UTC)
    except ValueError:
        return 0
    return (datetime.now(UTC) - then).days


def moved(folder: Path, home: Path, when: str) -> list[str]:
    """Models that changed since then, for an app that runs behind Kavach."""
    return drift.since(home, f"app|{slug(folder.resolve().name)}", when) if when else []


def still_open(report: Report, record: dict, models: list[str] | None = None) -> list[str]:
    """What a reader would ask about, in the order to do it."""
    results = record["test"].get("results", [])
    failed = sum(r["verdict"] == "got through" for r in results)
    unanswered = sum(not record["answers"].get(q["id"]) for q in QUESTIONS)
    count, days = len(report.blocking), _age(record["test"].get("when", "")) if results else 0
    steps = [
        (count, f"Fix {count} {'problem' if count == 1 else 'problems'} in the code"),
        (not results, "Test the running app"),
        (models, f"Test the running app again: {'; '.join(models or [])}"),
        (
            days > OLD and not models,
            f"Test the running app again: the last test is {days} days old",
        ),
        (failed, f"Fix {failed} failed {'test' if failed == 1 else 'tests'} of the running app"),
        (unanswered, f"Answer {unanswered} {'question' if unanswered == 1 else 'questions'}"),
    ]
    return [text for needed, text in steps if needed]


def sign(folder: Path, home: Path, report: Report, name: str, note: str) -> str | None:
    """Returns what is missing, or None once it is signed."""
    record = load(folder)
    if not name.strip():
        return "Type your name to sign."
    models = moved(folder, home, record["test"].get("when", ""))
    if still_open(report, record, models) and not note.strip():
        return "Some things are still open. Say why it may be released anyway."
    signed = {"name": name.strip()[:200], "when": _now(), "note": note.strip()[:2000]}
    signed["print"] = fingerprint(folder, report, record)
    seal, parts = _seal(home, signed), _parts(folder, record)
    record["signed"] = {**signed, "seal": seal, "parts": parts}
    save(folder, record)
    return None


def signature(folder: Path, report: Report, record: dict, home: Path) -> str:
    """none, valid, changed (something is different now) or broken (edited by hand)."""
    signed = record["signed"]
    if not signed:
        return "none"
    if not hmac.compare_digest(str(signed.get("seal", "")), _seal(home, signed)):
        return "broken"
    same = signed["print"] == fingerprint(folder, report, record)
    return "valid" if same and not moved(folder, home, signed["when"]) else "changed"


def evidence(report: Report, record: dict, policy: Policy) -> list[dict]:
    """For each law or standard: which clauses have evidence. Never a score or a verdict."""
    results = record["test"].get("results", [])
    chosen = policy.frameworks or list(FRAMEWORKS)
    laws = []
    for framework in chosen:
        rows: dict[str, list[str]] = {}
        for check, clause in FRAMEWORKS[framework]["clauses"].items():
            said = rows.setdefault(clause, [])
            if any(rule["check"] == check for rule in RULES.values()):
                found = sum(RULES[f.rule]["check"] == check for f in report.findings)
                said.append(f"code: {found} open" if found else "code: nothing found")
            if mine := [r for r in results if r.get("check") == check]:
                failed = sum(r["verdict"] == "got through" for r in mine)
                said.append(f"running app: {failed} of {len(mine)} failed")
            for q in QUESTIONS:
                if q["check"] == check:
                    done = "answered" if record["answers"].get(q["id"]) else "not answered"
                    said.append(f"{q['id'].replace('_', ' ')}: {done}")
        shown = [
            {"clause": clause, "evidence": list(dict.fromkeys(said))}
            for clause, said in rows.items()
        ]
        known = FRAMEWORKS[framework]
        laws.append({"name": known["name"], "status": known["status"], "clauses": shown})
    return laws


def look(folder: Path, home: Path, policy: Policy) -> dict:
    """Everything the window shows for one project, and the report as a page."""
    report, record = scan(read_project(folder), policy), load(folder)
    state = signature(folder, report, record, home)
    models = moved(folder, home, record["test"].get("when", ""))
    since = []
    if state == "changed":
        since = [*moved(folder, home, record["signed"]["when"]), *differs(folder, record)]
    record["signed"].pop("parts", None)  # only needed to work out the line above
    return {
        **record,
        "since": since,
        "questions": QUESTIONS,
        "open": still_open(report, record, models),
        "signature": state,
        "laws": evidence(report, record, policy),
        "html": page(report, record, policy, folder.resolve().name, state, models, since),
    }


_SIGNED = {
    "none": "Not signed yet.",
    "changed": "Signed by {name} on {when}, but something has changed since. Sign it again.",
    "broken": "The signature doesn't match this file, or it was made on another computer.",
    "valid": "Signed by {name} on {when}. Nothing has changed since.",
}


def page(
    report: Report,
    record: dict,
    policy: Policy,
    project: str,
    state: str,
    models: list[str],
    since: list[str],
) -> str:
    def table(rows) -> str:
        cells = ("".join(f"<td>{escape(str(c))}</td>" for c in row) for row in rows)
        return f"<table>{''.join(f'<tr>{row}</tr>' for row in cells)}</table>"

    signed, test = record["signed"], record["test"]
    line = _SIGNED[state].format(name=signed.get("name", ""), when=signed.get("when", ""))
    note = f"<p>Reason for open points: {escape(signed['note'])}</p>" if signed.get("note") else ""
    if since:
        note += f"<p>What changed: {escape(', '.join(since[:20]))}.</p>"
    left = still_open(report, record, models)
    parts = [
        f"<h2>Sign-off</h2><p>{escape(line)}</p>{note}",
        f"<p>Still open: {escape('; '.join(left))}.</p>" if left else "<p>Nothing is open.</p>",
        "<h2>People's answers</h2>",
        table((q["ask"], record["answers"].get(q["id"]) or "Not answered") for q in QUESTIONS),
        "<h2>Running app</h2>",
        f"<p>{escape(test['url'])}, {escape(test['when'])}</p>"
        + table((r["name"], r["verdict"], r["note"]) for r in test["results"])
        if test.get("results")
        else "<p>Not tested.</p>",
        "<h2>Laws and standards</h2><p><small>Which clauses this gives evidence for. It doesn't "
        "show that you comply. ISO 42001 is listed by area, because its wording isn't public."
        "</small></p>",
        *(
            f"<h3>{escape(law['name'])}</h3><small>{escape(law['status'])}</small>"
            + table(
                (c["clause"], ", ".join(c["evidence"]) or "No evidence") for c in law["clauses"]
            )
            for law in evidence(report, record, policy)
        ),
    ]
    return output.as_html(report, project, "".join(parts))
