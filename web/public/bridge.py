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


def agent(said, read, tool, arguments, policy_text):
    """One turn of an agent: the user speaks, a tool returns text, and the model proposes a call."""
    guard = Guard(parse_policy(policy_text.encode()))
    guard.policy = guard.policy.model_copy(update={"models": type(guard.policy.models)()})
    messages = [{"role": "user", "content": said}, {"role": "tool", "content": read}]
    review = guard.check_request({"model": "agent", "messages": messages})
    if review.blocked:
        found = next(r for r in review.fired if r.action == "block")
        reason = "Kavach saw the attack before the model did."
        return {"decision": "stopped early", "reason": reason, "clauses": found.clauses}
    # The model only ever saw placeholders, so that is what it can put in a call.
    masked = review.vault.mask(json.dumps(arguments, ensure_ascii=False))
    call = {"id": "1", "type": "function", "function": {"name": tool, "arguments": masked}}
    reply = guard.check_reply({"role": "assistant", "tool_calls": [call]}, review)
    passed = reply.get("tool_calls")
    judged = review.tools[0] if review.tools else None
    return {
        "decision": judged.decision if judged else "allow",
        "reason": judged.reason if judged else "This policy has no tool rules.",
        "arguments": json.loads((passed or [call])[0]["function"]["arguments"]),
        "clauses": [c for r in review.fired if r.check == "tools" for c in r.clauses],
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


METHODS = {"validate": validate, "scan": scan, "check": check, "attack": attack, "agent": agent}


def call(method, arguments):
    return json.dumps(METHODS[method](*json.loads(arguments)))


classify("warm up")
