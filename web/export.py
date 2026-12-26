"""Writes the numbers and framework text the console shows, straight from the Python code."""

import json
import runpy
from pathlib import Path

import yaml

from kavach.classifier import screen
from kavach.detect import LANGS, detect
from kavach.policy import FRAMEWORKS, Coding, load_policy
from kavach.redteam import NAMES, score, total, wilson
from kavach.scan import RULES, output, read_project, scan

SRC = Path(__file__).parent / "src"
SHOWN = ("name", "edition", "status", "source", "clauses")


def guard(text: str):
    return screen(text, load_policy().attack_threshold)


def rate(hits: int, n: int) -> dict:
    low, high = wilson(hits, n)
    return {"hits": hits, "total": n, "low": round(low, 3), "high": round(high, 3)}


def results(holdout: dict) -> dict:
    table = score(holdout, guard)
    versions = {
        "English word rules": lambda text: detect(text, ("en",)),
        "Word rules, three languages": detect,
        "Word rules and trained model": guard,
    }
    attacks = {category: holdout[category] for category in NAMES}
    return {
        "attacks": rate(*total(table, benign=False)),
        "normal": rate(*total(table, benign=True)),
        "categories": [
            {
                "id": category,
                "name": name,
                "languages": {
                    lang: dict(zip(("hits", "total"), table[category, lang], strict=True))
                    for lang in LANGS
                },
            }
            for category, name in NAMES.items()
        ],
        "versions": [
            {"name": name, **rate(*total(score(holdout, detector), benign=False))}
            for name, detector in versions.items()
        ],
        "missed": [
            {"category": category, "language": lang, "text": text}
            for category, by_language in attacks.items()
            for lang, prompts in by_language.items()
            for text in prompts
            if not guard(text)
        ],
        "wrong": [
            {"language": lang, "text": text, "check": found[0].check}
            for lang, prompts in holdout["benign"].items()
            for text in prompts
            if (found := guard(text))
        ],
    }


def sample(folder: Path) -> dict:
    """The example project, already scanned, so the console has something to show at once."""
    files = read_project(folder)
    report = scan(files, load_policy(SRC.parent / "start-policy.yaml"))
    result = {**report.as_dict(), "rules": RULES}
    result["html"] = output.as_html(report, folder.name)
    result["sarif"] = output.as_sarif(report)
    return {"name": "Synapse", "files": files, "report": result}


def agents() -> dict:
    """Totals from redteam/agents.json, which redteam/agents.py writes."""
    suites = json.loads((SRC.parents[1] / "redteam/agents.json").read_text("utf-8"))["suites"]
    return {
        "suites": [
            {
                "name": name.title(),
                "stopped": s["attacks"]["stopped"],
                "attacks": s["attacks"]["stopped"] + s["attacks"].get("through", 0),
                "alone": s["tasks"]["runs alone"],
                "tasks": sum(s["tasks"].values()),
            }
            for name, s in sorted(suites.items())
        ]
    }


def held() -> dict:
    """The first scene, decided by the real code, so the opening page needn't wait for Python."""
    scene = json.loads((SRC / "scenes.json").read_text("utf-8"))[0]
    agent = runpy.run_path(str(SRC.parent / "public/bridge.py"))["agent"]
    policy = (SRC.parent / "start-policy.yaml").read_text("utf-8")
    return agent(scene["said"], scene["read"], scene["tool"], scene["arguments"], policy)


def save(name: str, data: dict) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=1)
    (SRC / name).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    prompts = (SRC.parents[1] / "redteam/holdout.yaml").read_text(encoding="utf-8")
    save("results.json", results(yaml.safe_load(prompts)))
    save("frameworks.json", {i: {k: f[k] for k in SHOWN} for i, f in FRAMEWORKS.items()})
    save("coding.json", Coding().model_dump(include={"mask", "hold_commands"}))
    save("agents.json", agents())
    save("held.json", held())
    save("sample.json", sample(SRC.parents[1] / "synapse"))
