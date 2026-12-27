import pytest
from pydantic import ValidationError

from kavach.policy import FRAMEWORKS, RULE_IDS, load_policy, parse_policy
from kavach.record import QUESTIONS
from kavach.scan import RULES


def policy(text: str):
    return parse_policy(f"name: test\n{text}".encode())


def test_version_follows_the_file():
    assert policy("").version != policy("max_input_chars: 10").version


@pytest.mark.parametrize(
    "bad",
    [
        "frameworkz: []",
        "frameworks: [iso-99999]",
        "attack_action: {injecton: block}",
        "custom_rules: [{name: empty, phrases: []}]",
        "custom_rules: [{name: no words, phrases: ['!!']}]",
    ],
)
def test_mistakes_are_rejected(bad):
    with pytest.raises(ValidationError):
        policy(bad)


def test_frameworks_decide_which_checks_run_and_which_clauses_are_cited():
    dpdp = policy("frameworks: [dpdp]")
    assert dpdp.rule_for("injection") is None
    assert dpdp.rule_for("personal_data").clauses == [
        "DPDP Rules 2025 r. 6(1)(a) Masking and Virtual Tokens"
    ]
    both = policy("frameworks: [owasp-llm, eu-ai-act]")
    assert len(both.rule_for("injection").clauses) == 2


def test_every_framework_only_names_known_checks():
    known = RULE_IDS.keys() | {rule["check"] for rule in RULES.values()}
    known |= {question["check"] for question in QUESTIONS}
    for framework in FRAMEWORKS.values():
        assert framework["clauses"].keys() <= known


@pytest.mark.parametrize(
    ("model", "allowed"),
    [
        ("gpt-5-mini", True),
        ("GPT-5", True),
        ("gpt-5-preview", False),
        ("llama-4", False),
    ],
)
def test_deny_wins_over_allow(model, allowed):
    rules = policy("models: {allow: ['gpt-5*'], deny: ['*-preview']}")
    assert rules.models.permits(model) is allowed


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        ("Do you have GUARANTEED returns?", True),
        ("पक्का मुनाफ़ा मिलेगा?", True),
        ("I returned the guaranteed product", False),
    ],
)
def test_own_rules_match_whole_words_in_any_script(text, hit):
    rules = policy("custom_rules: [{name: No promises, phrases: [guaranteed returns, पक्का मुनाफा]}]")
    assert bool(rules.custom_hits(text, "request")) is hit


def test_own_rule_can_watch_replies_only():
    rules = policy("custom_rules: [{name: x, phrases: [secret], applies_to: reply}]")
    assert not rules.custom_hits("secret", "request")
    assert rules.custom_hits("secret", "reply")


def test_shipped_policy_loads():
    assert load_policy().rule_for("injection").action == "block"
