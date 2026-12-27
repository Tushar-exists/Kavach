"""Known holes in packages, from the public OSV database. It sends package names and versions."""

import json
import urllib.request

from .engine import accepted
from .findings import Finding, Report
from .wider import package_files, packages

OSV = "https://api.osv.dev/v1/querybatch"


def known_holes(files: dict[str, str], report: Report, ask=None) -> int:
    """Adds a finding for each package with a known hole, and returns how many were looked up."""
    listed = [
        (path, name, version, line)
        for path, text in files.items()
        if package_files(path)
        for name, version, line in packages(path, text)
        if version
    ][:1000]
    if not listed:
        return 0
    queries = [
        {
            "version": version,
            "package": {"name": name, "ecosystem": "npm" if path.endswith(".json") else "PyPI"},
        }
        for path, name, version, _ in listed
    ]
    answers = (ask or _ask)({"queries": queries}).get("results", [])
    for (path, name, version, line), answer in zip(listed, answers, strict=False):
        holes = [hole["id"] for hole in (answer or {}).get("vulns") or []]
        if holes and not accepted(files[path], line, "KV-SCAN-24"):
            more = f" and {len(holes) - 1} more" if len(holes) > 1 else ""
            detail = f"{name} {version} has {holes[0]}{more}"
            report.findings.append(Finding(path, line, "KV-SCAN-24", detail))
    report.sort()
    return len(listed)


def _ask(body: dict) -> dict:
    headers = {"content-type": "application/json"}
    request = urllib.request.Request(OSV, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.loads(answer.read())
