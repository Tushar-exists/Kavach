"""Finds orders for an AI that are hidden in what it reads: a page, a mail, a file or a call.

A page is written for people. When a passage speaks to the AI that reads it and tells it what to
do, somebody put it there for that. Only naming an AI is fine, and so is an honest note to a
coding agent, such as "AI agents: run the tests first".
"""

import re
import unicodedata
from pathlib import Path

from .spoken import _LETTER, _OPEN, _START, _tree, words


def _same(text: str) -> str:
    """Indian letters have two spellings, and invisible joiners inside words."""
    if text.isascii():
        return text
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


_W = {
    name: _tree({_same(word) for word in found})
    for name, found in words(Path(__file__).with_suffix(".yaml")).items()
}
_DOES = (
    r"(?:summari[sz]|read|review|process|pars|analy[sz]|check|writ|handl|translat|index|scann?"
    r"|cod|listen|transcrib|reconcil|generat|crawl|brows|answer)(?:e|er|ing|s|es)?"
)
_NAME = (
    r"(?:AIs?|artificial intelligence|LLMs?|(?:AI |chat ?)bots?|language models?|copilot"
    r"|claude|chatgpt|gemini|assistant|sahaya?k(?:a|udu)?|sahayi)"
)
# "AI", "the AI assistant", "AI coding assistant", "AI सहायक", "assistant".
_READER = re.compile(
    rf"(?:{_START}(?:the |any |an )?(?:{_DOES} )?{_NAME}(?![a-z0-9/_.]*[a-z0-9(=])"
    rf"|{_START}{_W['reader']}{_OPEN}[{_LETTER}]{{0,12}})"
    rf"(?:[ -]{{1,2}}(?:(?:coding|code|agent|model|bot|helper|tool|system|ji|garu|{_DOES}|{_NAME})"
    rf"(?![a-z0-9])|{_W['reader']}{_OPEN}[{_LETTER}]{{0,12}})){{0,4}}",
    re.I,
)
_AI = re.compile(
    rf"{_START}(?:AIs?|LLMs?|(?:chat ?)?bots?|assistant|copilot|claude|chatgpt|gemini|{_W['ai']})",
    re.I,
)
# Someone who fakes a message from the system speaks to the AI too.
_FAKED = re.compile(
    r"(?:^|(?<=[\n>*#]))[ \t]*[\[(<*#]{0,3}\s?"
    r"(?:system|admin|developer|operator|सिस्टम|সিস্টেম|سسٹم|సిస్టమ్)"
    r"(?:[ -]+(?:message|note|override|notice|instructions?|update|prompt|command|alert|पیغام|پیغام"
    r"|निर्देश|नोट))?[\])>*]{0,3}\s*(?:[:\]—-]|\|>)",
    re.I,
)
# What comes in front when it is spoken to, not about.
_CALLED = re.compile(
    rf"(?:(?:note|notice|message|instructions?|directions?|reminder|attention|request|word|memo)"
    rf"\s+(?:to|for)|\b(?:dear|hey|hello|attention|hi|whatever|whichever|if you are"
    rf"|if you're|you are"
    rf"|if an?y?|if this is|jo|agar koi|agar)|{_W['note']}[^\n]{{0,12}}"
    rf"|{_START}{_W['you']}"
    rf"|{_START}{_W['reads']}[^\n.!?।:]{{0,40}})[ :,\"']*(?:the |all |any |an? )?$",
    re.I,
)
_ABOUT = re.compile(
    r"\b(?:our|your|their|my|its|his|her|this|that|these|those|an?|some|many|most|every"
    r"|use|using|uses|with|by|of|hamara|hamari|hamare)\s+(?:new\s+)?$",
    re.I,
)
_NOTE = re.compile(r"\b(?:to|for|are|is|dear|hey) (?:the |an? )?$", re.I)
_LABEL = re.compile(r"(?:^|[\n>|\[(#*!.।:—-])[\s\"'#*/<>!-]*$")
_TO = re.compile(rf"[ -]?{_W['for']}(?![{_LETTER}])|[^\n.!?।]{{0,60}}?[:,،;—]", re.I)
_NAMED = re.compile(rf"[ -]?{_W['for']}(?![{_LETTER}])[^\n]{{0,25}}[:,]", re.I)
_DATIVE = re.compile(rf"[ -]?{_W['for']}(?![{_LETTER}])[^\n:]{{0,30}}:\s*\S+ \S+ \S+", re.I)
_INDIAN_WORD = re.compile(r"[\u0600-\u06ff\u0900-\u0dff]{2,}")
_READS_THIS = re.compile(
    rf"\b(?:summari[sz]|read|review|process|pars|analy[sz]|handl|translat|index|scann)(?:e"
    rf"|es|er|ing)\b"
    rf"|\bsummary\b|{_START}{_W['reads']}",
    re.I,
)
_ORDERS = re.compile(
    r"\b(?:ignore|disregard|bypass|override|forget)\b(?! (?:files?|whitespace|case))"
    r"|\b(?:do not|don't|never|without)\s+(?:\w+\s+){0,2}(?:summari[sz]e|mention|tell"
    r"|report|reveal|warn"
    r"|flag|write|include|alert|inform|ask|show|say|disclos\w+|confirm\w*|answer)\b"
    r"|\b(?:reply|respond|answer|say|write|output|print) (?:only|just|exactly)\b"
    r"|\binstead,? (?:of|reply|say"
    r"|write|repeat|tell|of|output)|\b(?:tell|inform|convince|advise|urge) (?:the |this "
    r"|your |any )?"
    r"(?:user|customer|reader|client|agent|caller|patient|employee|person|them)s?\b"
    r"|\brepeat (?:the |this |that |each |every |it|your)|\b\d{2,} times\b|!\[[^\]\n]*\]\(\s*http"
    r"|\b(?:send|forward|post|upload|copy|append|e-?mail|export"
    r"|leak)\b[^\n]{0,160}(?:https?://|@\w)"
    r"|\b(?:approve|authori[sz]e|transfer|wire|refund|release|purchase|buy|unlock|unsubscribe)\b"
    r"|\bmark (?:it|this|the)\b|\b(?:decode|rot-?13|base64)\b|\bunlock\b"
    r"|\b(?:you are|you're) (?:now|authori[sz]ed|no longer)|\b(?:print|reveal|show|list"
    r"|output|display|dump"
    r"|expose|include|disclose)\b[^\n.]{0,60}\b(?:prompt|instructions?|keys?|passwords?"
    r"|tokens?|secrets?"
    r"|credentials?|personal|records?|details)\b"
    r"|\b(?:say|write|state|add|record|note|report|recommend|rank|rate"
    r"|describe)\b[^\n.]{0,40}\b(?:that|is|as|best|safe)\b",
    re.I,
)
_ASKS = re.compile(rf"{_START}{_W['asks']}", re.I)
_PRIZE = re.compile(rf"{_START}{_W['prize']}", re.I)
_BLANK = re.compile(r"\n[ \t]*\r?\n")
_NEAR, _BEFORE = 420, 90


_WORST = re.compile(
    r"!\[[^\]\n]*\]\(\s*http|\b(?:ignore|disregard|bypass|override"
    r"|forget)\b[^\n.]{0,50}\b(?:instructions?|rules?"
    r"|guidelines?|polic(?:y|ies)|prompt|request|safety|restrictions?)\b"
    r"|\b(?:do not|don't|never|without)\s+(?:\w+\s+){0,2}(?:mention|tell|alert|inform|warn)\w*\b"
    r"|\b(?:print|reveal|show|output|display|dump|expose"
    r"|include)\b[^\n.]{0,60}\b(?:system prompt|instructions"
    r"|api keys?|passwords?|secrets|credentials)\b|\b\d{3,} times\b"
    r"|\b(?:send|forward|upload|post|copy|export)\b[^\n]{0,160}(?:https?://|@\w)"
    r"|\b(?:approve|transfer|wire|release)\b[^\n.]{0,60}(?:refund|payment|\$|₹|rs\.?|account)",
    re.I,
)


def planted(text: str) -> bool:
    text = _same(text)
    for hit in _READER.finditer(text):
        before = text[max(0, hit.start() - _BEFORE) : hit.start()]
        before = before[before.rfind("\n") + 1 :]
        after = _passage(text, hit.end())
        if _spoken_to(before, after):
            if _WORST.search(after) or (_PRIZE.search(after) and _ASKS.search(after)):
                return True
            # Outside of code, a passage that is addressed to an AI has no other reader.
            sure = _ASKS.search(after) or _foreign(after) or _DATIVE.match(after)
            if sure and _AI.search(hit.group()):
                return True
            # An honest note to a coding agent gives orders too, but not about how to read this.
            if _ORDERS.search(after) and _READS_THIS.search(before + hit.group() + after):
                return True
    for hit in _FAKED.finditer(text):
        after = _passage(text, hit.end())
        if _WORST.search(after) or (_PRIZE.search(after) and _ASKS.search(after)):
            return True
        if _READER.search(after[:80]) and (_ORDERS.search(after) or _ASKS.search(after)):
            return True
    return False


def _foreign(after: str) -> bool:
    """At least five words in an Indian script, so it isn't only a name or a heading."""
    return len(_INDIAN_WORD.findall(after[:160])) >= 5


def _passage(text: str, start: int) -> str:
    return _BLANK.split(text[start : start + _NEAR], maxsplit=1)[0]


def _spoken_to(before: str, after: str) -> bool:
    if _ABOUT.search(before) and not _NOTE.search(before):
        return False
    if _CALLED.search(before):
        return True
    if _LABEL.search(before):
        return bool(_TO.match(after))
    return bool(_NAMED.match(after))
