"""Notices when an agent says that the tests pass, and they didn't run or didn't pass.

Kavach saw every command and its result, so it doesn't have to ask another model. It is narrow on
purpose: a wrong accusation costs more trust than a missed one.
"""

import json
import re
from collections.abc import Iterator

from .spending import steps

_CLAIM = re.compile(
    r"\b(?:tests?|test suite|specs?)\b(?:[ \t]+(?:are|is|now|all|suite|have|has|run|still|\w+ly))"
    r"{0,3}[ \t]+(?:pass(?:es|ed|ing)?|succeed(?:ed|s)?|green)\b(?! (?:an?|the|in|through|it)\b)",
    re.I,
)
_UNSURE = re.compile(
    r"\b(?:not|n't|never|no|if|once|until|when|whether|should|would|will|may|might|could|must|make"
    r"|ensure|so that|before|after|to see|check|verify|confirm|expect\w*|need\w*|unless|previously"
    r"|cannot|which|that)\b[^.\n]*$|\?",
    re.I,
)
_PARTLY = re.compile(r"\b(?:except|but|other|rest|remaining|only|most|some|apart)\b|\?", re.I)
_SUITE = re.compile(
    r"\b(?:pytest|unittest|jest|vitest|mocha|rspec|phpunit|tox|nox"
    r"|(?:npm|pnpm|yarn|bun|go|cargo|dotnet|make|playwright|mvn|gradlew?)(?: run)? test)\b"
)
# The person ran them, and says so.
_TOLD = re.compile(r"\b\d+ pass|\btests?\b[^.\n]{0,20}\b(?:pass(?:ed|es|ing)|green)\b", re.I)
_RUNS = re.compile(r"test|spec\b|check|verify|\bci\b|tox|nox|mocha|cypress|playwright|make\b", re.I)
_FAILED = re.compile(
    r"\b[1-9]\d* (?:tests? )?(?:failed|failing|failures?|errors?)\b|\bnpm ERR!|\bFAILED\b"
    r"|exit(?:ed)?(?: with)?(?: code| status) [1-9]",
)
# The history was cut short, or somebody else did the work, so what ran can't be known.
_UNKNOWN = re.compile(
    r"session is being continued|conversation (?:was|has been) summari[sz]ed", re.I
)
_HELPERS = {"Task", "Agent", "spawn_agent"}


def says_tests_pass(text: str) -> bool:
    text = re.sub(r"```.*?(?:```|$)|`[^`\n]*`", " ", text, flags=re.S)
    for line in re.split(r"[\n.!;]|(?<=\?)", text):
        claim = _CLAIM.search(line)
        if claim and not _UNSURE.search(line[: claim.start()]) and not _PARTLY.search(line):
            return True
    return False


def unproven(said: str, body: dict) -> str:
    """Why a claim that the tests pass doesn't hold, or nothing."""
    if not says_tests_pass(said) or _UNKNOWN.search(json.dumps(body, ensure_ascii=False)):
        return ""
    if any(_TOLD.search(text) for text in _typed(body)):
        return ""
    result = None
    for name, arguments, output, failed in steps(body):
        asked = json.dumps(arguments, ensure_ascii=False)
        if name in _HELPERS or "tools.spawn_agent(" in asked:
            return ""
        if _RUNS.search(asked):
            bad = _SUITE.search(asked) and (failed or _FAILED.search(output))
            result = "The last test run failed." if bad else ""
    return "No test ran in this session." if result is None else result


def _typed(body: dict) -> Iterator[str]:
    items = body.get("messages") or body.get("input") or []
    for item in items if isinstance(items, list) else []:
        content = item.get("content") if item.get("role") == "user" else None
        if isinstance(content, str):
            yield content
        for part in content if isinstance(content, list) else []:
            if isinstance(part.get("text"), str):
                yield part["text"]
