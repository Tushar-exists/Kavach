"""Everything the console asks Kavach to do. Runs in the browser through Pyodide."""

import json
import time
from pathlib import Path

import yaml
from pydantic import ValidationError

from kavach.classifier import classify, screen
from kavach.guard import Guard
from kavach.policy import parse_policy
from kavach.redteam import NAMES, score
from kavach.scan import RULES, output
from kavach.scan import scan as run_scan


def validate(policy_text):
    try:
        return {"version": parse_policy(policy_text.encode()).version}
    except ValidationError as error:
        first = error.errors()[0]
        return {"error": f"{'.'.join(map(str, first['loc'])) or 'policy'}: {first['msg']}"}
    except yaml.YAMLError as error:
        return {"error": str(error).splitlines()[0]}


def scan(files, policy_text, project):
    report = run_scan(files, parse_policy(policy_text.encode()))
    return {
        **report.as_dict(),
        "rules": RULES,
        "html": output.as_html(report, project),
        "sarif": output.as_sarif(report),
    }


def check(text, model, policy_text):
    policy = parse_policy(policy_text.encode())
    start = time.perf_counter()
    body = {"model": model, "messages": [{"role": "user", "content": text}]}
    review = Guard(policy).check_request(body)
    ms = (time.perf_counter() - start) * 1000
    return {
        "action": review.action,
        "sees": None if review.blocked else review.body["messages"][-1]["content"],
        "found": [
            {
                "check": f.check,
                "words": [w for w in f.evidence if not w.startswith("model ")],
                "confidence": next((w[6:] for w in f.evidence if w.startswith("model ")), None),
            }
            for f in screen(text, policy.attack_threshold)
        ],
        "rules": [
            {"id": r.id, "check": r.check, "action": r.action, "clauses": r.clauses}
            for r in review.fired
        ],
        "version": policy.version,
        "ms": round(ms, 1),
    }


def attack(policy_text):
    """Send every prompt in the unseen set through the guard, using this policy."""
    policy = parse_policy(policy_text.encode())
    guard = Guard(policy)
    model = "red-team"
    guard.policy = policy.model_copy(update={"models": type(policy.models)()})

    def stopped(text):
        body = {"model": model, "messages": [{"role": "user", "content": text}]}
        return guard.check_request(body).blocked

    table = score(yaml.safe_load(Path("redteam/holdout.yaml").read_text("utf-8")), stopped)
    return [
        {
            "id": name,
            "name": NAMES.get(name, "Normal requests"),
            "language": lang,
            "hits": hits,
            "total": n,
        }
        for (name, lang), (hits, n) in table.items()
    ]


METHODS = {"validate": validate, "scan": scan, "check": check, "attack": attack}


def call(method, arguments):
    return json.dumps(METHODS[method](*json.loads(arguments)))


classify("warm up")
