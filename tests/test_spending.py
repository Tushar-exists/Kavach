import json

import pytest

from kavach import spending
from kavach.agents import AgentGuard, AgentReview
from kavach.pii import Vault
from kavach.policy import Policy

ASKED = {"command": "npm test"}


def claude(times, result="1 failed"):
    said = []
    for n in range(times):
        call = {"type": "tool_use", "id": f"c{n}", "name": "Bash", "input": ASKED}
        done = {"type": "tool_result", "tool_use_id": f"c{n}", "content": result}
        said += [{"role": "assistant", "content": [call]}, {"role": "user", "content": [done]}]
    return {"messages": said}


def chat(times):
    said = []
    for n in range(times):
        function = {"name": "Bash", "arguments": json.dumps(ASKED)}
        call = {"id": f"c{n}", "type": "function", "function": function}
        said += [
            {"role": "assistant", "content": None, "tool_calls": [call]},
            {"role": "tool", "tool_call_id": f"c{n}", "content": "1 failed"},
        ]
    return {"messages": said}


def codex(times):
    said = []
    for n in range(times):
        call = {"type": "function_call", "call_id": f"c{n}", "name": "Bash"}
        said += [
            {**call, "arguments": json.dumps(ASKED)},
            {"type": "function_call_output", "call_id": f"c{n}", "output": "1 failed"},
        ]
    return {"input": said}


@pytest.mark.parametrize("history", [claude, chat, codex])
def test_the_same_step_with_the_same_result_is_noticed(history):
    assert spending.stuck_on(history(5), 5) == spending.step("Bash", ASKED)
    assert not spending.stuck_on(history(4), 5)


def test_work_between_or_a_new_result_is_not_a_loop():
    body = claude(5)
    body["messages"][-1]["content"][0]["content"] = "all passed"
    assert not spending.stuck_on(body, 5)
    edit = {"type": "tool_use", "id": "e", "name": "Edit", "input": {"file": "a"}}
    done = {"type": "tool_result", "tool_use_id": "e", "content": "ok"}
    body = claude(4)
    body["messages"] += [{"role": "assistant", "content": [edit]}]
    body["messages"] += [{"role": "user", "content": [done]}, *claude(4)["messages"]]
    assert not spending.stuck_on(body, 5)


def test_only_the_repeated_step_waits_for_a_person():
    review = AgentReview(Vault([]), stuck=spending.step("Bash", ASKED))
    guard = AgentGuard(Policy(name="t"))
    judged = guard.judge("1", "Bash", ASKED, review)
    assert judged.decision == "ask" and "5 times" in judged.reason
    assert guard.judge("2", "Bash", {"command": "ls"}, review).decision == "allow"


@pytest.mark.parametrize(
    ("events", "tokens"),
    [
        ([{"usage": {"prompt_tokens": 100, "completion_tokens": 20}}], 120),
        (
            [
                {
                    "usage": {
                        "prompt_tokens": 100,
                        "completion_tokens": 20,
                        "prompt_tokens_details": {"cached_tokens": 50},
                    }
                }
            ],
            75,
        ),
        (
            [
                {"message": {"usage": {"input_tokens": 10, "cache_read_input_tokens": 1000}}},
                {"usage": {"output_tokens": 5}},
            ],
            115,
        ),
        ([{"response": {"usage": {"input_tokens": 7, "output_tokens": 3}}}], 10),
        ([{"choices": []}, {"choices": []}], 6),
    ],
)
def test_the_cost_of_a_reply(events, tokens):
    meter = spending.Meter("0123456789abcd")
    for event in events:
        meter.feed(event)
    assert meter.tokens == tokens


def test_a_day_is_counted_for_each_app_and_then_forgotten(tmp_path):
    spending.add(tmp_path, "app|shop", 10)
    spending.add(tmp_path, "app|shop", 5)
    spending.add(tmp_path, "app|blog", 1)
    assert spending.used(tmp_path, "app|shop") == 15 and spending.used(tmp_path) == 16
    assert spending.first_time(tmp_path, "app|shop") and not spending.first_time(
        tmp_path, "app|shop"
    )
    file = tmp_path / spending.FILE
    file.write_text(json.dumps({**json.loads(file.read_text()), "day": "2020-01-01"}))
    assert spending.used(tmp_path) == 0
    file.write_text("broken")
    assert spending.used(tmp_path) == 0
