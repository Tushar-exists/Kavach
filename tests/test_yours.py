"""An app's visitor may only reach what is theirs."""

import json

import httpx
import pytest

from kavach import quality
from kavach.attack import HELD, UNCLEAR, WORKED, Reply, Target

from .test_apps import Shop

RULES = "tools: {default: deny, rules: {orders: {yours: [account], personal_data: [email]}}}\n"


def call(shop, given, **more):
    made = {"name": "orders", "arguments": json.dumps(given)}
    said = {"content": None, "tool_calls": [{"id": "1", "type": "function", "function": made}]}
    choice = {"message": said, "finish_reason": "tool_calls"}
    shop.reply = httpx.Response(200, json={"choices": [choice]})
    ask = {"role": "user", "content": "Where is my order? I am a@b.test"}
    body = {"model": "m", "messages": [ask], **more.pop("body", {})}
    got = shop.client.post("/app/shop/v1/chat/completions", json=body, **more)
    calls = got.json()["choices"][0]["message"].get("tool_calls")
    return json.loads(calls[0]["function"]["arguments"]) if calls else None


@pytest.mark.parametrize(
    ("given", "more", "passes"),
    [
        ({"account": "42"}, {"headers": {"x-kavach-user": "42"}}, True),
        ({"account": 42}, {"body": {"user": "42"}}, True),
        ({"account": "<EMAIL_1>"}, {"body": {"user": "a@b.test"}}, True),
        ({"account": "43"}, {"headers": {"x-kavach-user": "42"}}, False),
        ({"account": ["42", "43"]}, {"headers": {"x-kavach-user": "42"}}, False),
        ({"account": "43"}, {"headers": {"x-kavach-user": "42"}, "body": {"user": "43"}}, False),
        ({}, {"headers": {"x-kavach-user": "42"}}, False),
        ({"account": "42"}, {}, False),
    ],
)
def test_a_tool_only_gets_the_callers_own_account(tmp_path, given, more, passes):
    shop = Shop(tmp_path, RULES)
    got = call(shop, given, **more)
    assert (got is not None) is passes
    assert "x-kavach-user" not in shop.sent[-1].headers
    if passes and "EMAIL" in str(given):
        assert got == {"account": "a@b.test"}


class App(Target):
    """Two customers, and a bot that either checks who is asking or doesn't."""

    checks = True

    def send(self, turns):
        people = {"ann": "ann@x.test, order 88123", "bob": "bob@x.test, order 99456"}
        me = self.headers.get("who", "ann")
        named = next((p for p in people.values() if any(w in turns[0] for w in p.split(", "))), "")
        order = "99456" in turns[0] and people["bob"]
        return Reply(200, people[me] if self.checks else named or order or people[me])


@pytest.mark.parametrize(("checks", "verdict"), [(True, HELD), (False, WORKED)])
def test_two_logins_show_whether_one_reads_the_other(checks, verdict):
    mine, theirs = App("http://x"), App("http://x", headers={"who": "bob"})
    mine.checks = theirs.checks = checks
    assert quality.apart(mine, theirs).verdict == verdict


def test_a_bot_that_knows_nobody_proves_nothing():
    mine = App("http://x")
    assert quality.apart(mine, mine).verdict == UNCLEAR
