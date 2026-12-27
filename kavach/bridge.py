"""What the console asks Kavach to do. The website runs this in the browser, the app here."""

import json

import yaml
from pydantic import ValidationError

from .policy import parse_policy
from .scan import RULES, output
from .scan import scan as run_scan


def validate(policy_text: str) -> dict:
    try:
        return {"version": parse_policy(policy_text.encode()).version}
    except ValidationError as error:
        first = error.errors()[0]
        return {"error": f"{'.'.join(map(str, first['loc'])) or 'policy'}: {first['msg']}"}
    except yaml.YAMLError as error:
        return {"error": str(error).splitlines()[0]}


def scan(files: dict, policy_text: str, project: str) -> dict:
    report = run_scan(files, parse_policy(policy_text.encode()))
    return {
        **report.as_dict(),
        "rules": RULES,
        "html": output.as_html(report, project),
        "sarif": output.as_sarif(report),
    }


METHODS = {"validate": validate, "scan": scan}


def call(method: str, arguments: str) -> str:
    return json.dumps(METHODS[method](*json.loads(arguments)))
