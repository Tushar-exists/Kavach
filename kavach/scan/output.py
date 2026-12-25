"""A report as text for people, SARIF for GitHub, and a page to print or file."""

import json
from collections import Counter
from html import escape

from .findings import RULES, SEVERITIES, Report

_SARIF_LEVEL = {"low": "note", "medium": "warning", "high": "error", "critical": "error"}
_SECURITY_SCORE = {"low": "3.0", "medium": "5.5", "high": "8.0", "critical": "9.5"}


def as_text(report: Report) -> str:
    lines = [
        f"{f.severity:8} {f.rule}  {f.path or 'project'}{f':{f.line}' if f.line else ''}  "
        f"{RULES[f.rule]['title']}. {f.detail}"
        for f in report.findings
    ]
    if report.unread:
        lines.append(f"not scanned, syntax errors: {', '.join(report.unread)}")
    verdict = f"blocked by {len(report.blocking)}" if report.blocking else "ready to release"
    accepted = f", {report.accepted} accepted" if report.accepted else ""
    lines.append(f"\n{report.files} files, {len(report.findings)} findings{accepted}: {verdict}")
    return "\n".join(lines)


def as_json(report: Report) -> str:
    return json.dumps({**report.as_dict(), "rules": RULES}, ensure_ascii=False, indent=2)


def as_sarif(report: Report) -> str:
    rules = [
        {
            "id": rule_id,
            "shortDescription": {"text": rule["title"]},
            "fullDescription": {"text": rule["why"]},
            "help": {"text": rule["fix"]},
            "defaultConfiguration": {"level": _SARIF_LEVEL[rule["severity"]]},
            "properties": {
                "tags": ["security", "ai-governance"],
                "security-severity": _SECURITY_SCORE[rule["severity"]],
            },
        }
        for rule_id, rule in RULES.items()
    ]
    results = [
        {
            "ruleId": f.rule,
            "level": _SARIF_LEVEL[f.severity],
            "message": {
                "text": f"{f.detail}. {RULES[f.rule]['fix']}"
                + (f" ({'; '.join(f.clauses)})" if f.clauses else "")
            },
            # GitHub needs a file for every result, so project-wide ones sit on the policy.
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": f.path or "policy.yaml"},
                        "region": {"startLine": f.line or 1},
                    }
                }
            ],
        }
        for f in report.findings
    ]
    tool = {
        "name": "Kavach",
        "informationUri": "https://github.com/Tushar-exists/Kavach",
        "rules": rules,
    }
    return json.dumps(
        {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [{"tool": {"driver": tool}, "results": results}],
        },
        ensure_ascii=False,
        indent=2,
    )


_STYLE = """
@page{margin:16mm}body{font:15px/1.5 system-ui,sans-serif;max-width:860px;margin:40px auto;
padding:0 20px;color:#16181d}h1{font-size:28px;margin:0}h2{font-size:18px;margin:36px 0 8px}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px 12px 8px 0;
border-top:1px solid #d9dce3;vertical-align:top}code{font-size:13px}small{color:#5a6070}
section{break-inside:avoid;border-top:1px solid #d9dce3;padding:14px 0}section p{margin:4px 0}
.verdict{font-size:18px;margin:8px 0 0}
"""


def as_html(report: Report, project: str) -> str:
    count = Counter(f.severity for f in report.findings)
    totals = "".join(f"<td><b>{count[s]}</b> {s}</td>" for s in reversed(SEVERITIES))
    findings = "".join(
        f"<section><b>{escape(RULES[f.rule]['title'])}</b> <small>{f.severity}, {f.rule}</small>"
        f"<p>{escape(f.detail)}. <code>{escape(f.path)}{f':{f.line}' if f.line else ''}</code></p>"
        f"<p>{escape(RULES[f.rule]['why'])} {escape(RULES[f.rule]['fix'])}</p>"
        f"<small>{escape('; '.join(f.clauses))}</small></section>"
        for f in report.findings
    )
    inventory = "".join(
        f"<tr><td>{escape(c.name)}</td><td>{c.kind}</td>"
        f"<td>{ {True: 'Approved', False: 'Not approved', None: ''}[c.approved] }</td>"
        f"<td><code>{escape(c.path)}:{c.line}</code></td></tr>"
        for c in report.components
    )
    blocked = len(report.blocking)
    verdict = f"Not ready to release: {blocked} to fix" if blocked else "Ready to release"
    return (
        f"<!doctype html><html lang=en><meta charset=utf-8><title>{escape(project)}: AI governance "
        f"report</title><style>{_STYLE}</style><h1>{escape(project)}</h1>"
        f"<p class=verdict>{verdict}</p><small>{report.files} files checked against "
        f"{escape(report.policy)}. Blocks at {report.fail_on} and above.</small>"
        f"<h2>Findings</h2><table><tr>{totals}</tr></table>{findings or '<p>None.</p>'}"
        f"<h2>AI bill of materials</h2><table>{inventory}</table>"
        f"<p><small>An engineering report, not legal advice. It covers what can be seen in the "
        f"code.</small></p></html>"
    )
