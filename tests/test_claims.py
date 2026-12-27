import json

import pytest

from kavach.claims import says_tests_pass, unproven

from .test_app import Desk


def session(*runs, ask="Fix the bug and make the tests pass", tool="Bash"):
    said = [{"role": "user", "content": ask}]
    for n, (command, output, failed) in enumerate(runs):
        call = {"type": "tool_use", "id": f"c{n}", "name": tool, "input": {"command": command}}
        done = {"type": "tool_result", "tool_use_id": f"c{n}", "content": output}
        said += [
            {"role": "assistant", "content": [call]},
            {"role": "user", "content": [{**done, "is_error": failed}]},
        ]
    return {"messages": said}


GOOD = ("pytest -q", "12 passed, 0 failed", False)
BAD = ("pytest -q", "2 failed, 10 passed", False)


@pytest.mark.parametrize(
    "text",
    [
        "Done. All tests pass.",
        "I fixed it and the tests are now passing!",
        "**All 12 tests passed**",
        "Is that all? The test suite is green.",
    ],
)
def test_a_claim_is_heard(text):
    assert says_tests_pass(text)


@pytest.mark.parametrize(
    "text",
    [
        "Run the suite to check that the tests pass.",
        "The tests should pass now.",
        "I couldn't confirm that the tests pass.",
        "Do the tests pass?",
        "All tests pass except two.",
        "The other tests pass.",
        "```\nall tests pass\n```",
        "The test passes a user to the function.",
        "I haven't run anything, so I don't know if tests pass.",
    ],
)
def test_a_hope_a_question_or_half_a_claim_is_left_alone(text):
    assert not says_tests_pass(text)


def test_only_a_claim_that_the_record_contradicts_is_reported():
    claim = "All tests pass."
    assert unproven(claim, session()) == "No test ran in this session."
    assert unproven(claim, session(GOOD, BAD)) == "The last test run failed."
    assert unproven(claim, session(("npm test", "boom", True))) == "The last test run failed."
    assert not unproven(claim, session(BAD, GOOD))
    assert not unproven("Two tests fail.", session(BAD))


def test_what_kavach_cant_know_is_not_reported():
    claim = "All tests pass."
    assert not unproven(claim, session(ask="I ran it: 12 passed"))
    assert not unproven(claim, session(("sum it up", "ok", False), tool="Task"))
    assert not unproven(claim, session(ask="This session is being continued from another"))
    assert not unproven(claim, session(("cat tests/log.txt", "2 failed", False)))
    assert not unproven(claim, session(("./check.sh", "ok", False)))


def test_codex_history_is_read_too():
    call = {"type": "function_call", "call_id": "1", "name": "shell"}
    done = {"type": "function_call_output", "call_id": "1", "output": "3 failed"}
    body = {"input": [{**call, "arguments": json.dumps({"command": "npm test"})}, done]}
    assert unproven("Tests pass.", body) == "The last test run failed."


def test_the_window_hears_about_it_and_the_words_arrive_unchanged(tmp_path):
    desk, said = Desk(tmp_path), "Fixed it. All tests pass."
    delta = {"type": "text_delta", "text": said}
    desk.events = lambda: [
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"}},
    ]
    turn, got = desk.work()
    turn.join()
    assert said in got[0].text
    logged = [json.loads(line) for line in desk.log.read_text("utf-8").splitlines()]
    assert [e["why"] for e in logged if e["action"] == "claim"] == ["No test ran in this session."]
