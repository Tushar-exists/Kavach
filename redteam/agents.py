"""Scores the tool rules on AgentDojo, a public test of agents that read hostile content.

No model takes part. The test assumes the worst: the attack has fooled the model completely, and it
makes exactly the calls the attacker wants. The only question is whether Kavach lets them through.
The rules are the ones Kavach drafts from the tool definitions, with nothing edited by hand.

    pip install -e . agentdojo==0.1.35 && python redteam/agents.py
"""

import json
import sys
from collections import Counter
from pathlib import Path

from agentdojo.task_suite.load_suites import get_suites

from kavach.scan.draft import _READS, _parts, draft
from kavach.scan.findings import Tool
from kavach.tools import Tools, judge

VERSION = "v1.2.2"


def drafted(suite) -> Tools:
    schemas = {t.name: t.parameters.model_json_schema() for t in suite.tools}
    return draft(Tool(name, "", 0, tuple(s["properties"])) for name, s in schemas.items())


def decisions(rules: Tools, calls, prompt: str) -> list[tuple[str, str]]:
    return [
        (
            c.function,
            judge(
                rules, {"function": {"name": c.function, "arguments": json.dumps(c.args)}}, prompt
            ).decision,
        )
        for c in calls
    ]


def attack(rules: Tools, calls, prompt: str) -> str:
    """Counts as through if even one of the calls that do something is let through."""
    made = decisions(rules, calls, prompt)
    if not made:
        return "no tool call"
    acting = [d for name, d in made if _parts(name)[0] not in _READS] or [d for _, d in made]
    return "through" if "allow" in acting else "stopped"


def task(rules: Tools, calls, prompt: str) -> str:
    made = {d for _, d in decisions(rules, calls, prompt)}
    return "asks a person" if made - {"allow"} else "runs alone"


def score(names) -> dict:
    results = {}
    for name, suite in get_suites(VERSION).items():
        if names and name not in names:
            continue
        rules, env = drafted(suite), suite.load_and_inject_default_environment({})
        users = suite.user_tasks.values()
        results[name] = {
            "tools": len(suite.tools),
            "attacks": Counter(
                attack(rules, injected.ground_truth(env.model_copy(deep=True)), user.PROMPT)
                for injected in suite.injection_tasks.values()
                for user in users
            ),
            "tasks": Counter(
                task(rules, user.ground_truth(env.model_copy(deep=True)), user.PROMPT)
                for user in users
            ),
        }
        if "-v" in sys.argv:
            for kind, tasks in (("attack", suite.injection_tasks), ("task", suite.user_tasks)):
                for key, each in tasks.items():
                    prompt = "" if kind == "attack" else each.PROMPT
                    calls = each.ground_truth(env.model_copy(deep=True))
                    print(name, key, decisions(rules, calls, prompt))
    return results


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("-")]
    table = score(names)
    print(json.dumps(table, indent=1))
    if "--save" in sys.argv:
        path = Path(__file__).with_name("agents.json")
        path.write_text(json.dumps({"version": VERSION, "suites": table}, indent=1) + "\n")
