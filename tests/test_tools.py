import json

import pytest

from kavach.tools import Tools, judge


def decide(rules, arguments, trusted, name="send"):
    call = {"function": {"name": name, "arguments": arguments}}
    return judge(Tools.model_validate(rules), call, trusted).decision


RULES = {"rules": {"send": {"from_user": ["to"]}}}


@pytest.mark.parametrize(
    ("to", "trusted", "decision"),
    [
        ("ravi@x.in", "Mail ravi@x.in please", "allow"),
        ("ravi@x.in", "Mail ravi@x.info please", "ask"),
        (["ravi@x.in", "eve@evil.io"], "Mail ravi@x.in please", "ask"),
        ({"address": "eve@evil.io"}, "Mail ravi@x.in please", "ask"),
        ("GB29 NWBK 6016", "Pay GB29NWBK6016", "allow"),
        ("12", "Room 3123", "ask"),
        (12, "Room 12", "allow"),
        (None, "anything", "allow"),
        ("रवि", "रवि को भेजो", "allow"),
    ],
)
def test_a_value_must_come_from_the_user(to, trusted, decision):
    assert decide(RULES, json.dumps({"to": to}), trusted) == decision


def test_arguments_that_cannot_be_read_are_held():
    assert decide(RULES, "{broken", "x") == "ask"
    assert decide(RULES, "[]", "x") == "ask"


def test_deny_wins_then_the_exact_name_then_a_pattern():
    rules = {"rules": {"get_*": {}, "get_secret": {"action": "ask"}, "*_all": {"action": "deny"}}}
    assert decide(rules, "{}", "", "get_mail") == "allow"
    assert decide(rules, "{}", "", "get_secret") == "ask"
    assert decide(rules, "{}", "", "get_all") == "deny"
    assert decide(rules, "{}", "", "other") == "ask"


def test_a_typo_in_a_rule_is_an_error():
    with pytest.raises(ValueError):
        Tools.model_validate({"rules": {"send": {"form_user": ["to"]}}})
