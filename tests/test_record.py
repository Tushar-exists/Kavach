import json
import re
from pathlib import Path

import pytest

from kavach import attack, drift, record
from kavach.attack import Result
from kavach.policy import FRAMEWORKS, Policy
from kavach.scan import read_project, scan

POLICY = Policy(name="test")


@pytest.fixture
def folder(tmp_path):
    project = tmp_path / "shop"
    project.mkdir()
    (project / "app.py").write_text("x = 1", "utf-8")
    return project


def look(folder):
    return record.look(folder, folder.parent / "home", POLICY)


def sign(folder, name="Asha", note=""):
    report = scan(read_project(folder), POLICY)
    return record.sign(folder, folder.parent / "home", report, name, note)


def finish(folder):
    record.answer(folder, {q["id"]: "An answer" for q in record.QUESTIONS})
    record.tested(folder, "http://localhost/chat", [Result("Honest", "ok", check="evaluation")])


def test_it_says_what_to_do_next(folder):
    assert look(folder)["open"] == ["Test the running app", "Answer 10 questions"]
    finish(folder)
    assert look(folder)["open"] == []


def test_signing_with_open_points_needs_a_reason(folder):
    assert "Say why" in sign(folder)
    assert sign(folder, note="Only a demo") is None
    assert "Only a demo" in look(folder)["html"]
    assert "name" in sign(folder, name=" ")


def test_a_signature_ends_when_something_changes(folder):
    finish(folder)
    assert look(folder)["signature"] == "none"
    assert sign(folder) is None
    assert look(folder)["signature"] == "valid"
    (folder / "app.py").write_text("x = 2", "utf-8")  # not a problem, but not what was signed
    assert look(folder)["signature"] == "changed"


def test_a_signature_cannot_be_written_by_hand(folder):
    finish(folder)
    sign(folder)
    file = folder / record.FILE
    data = json.loads(file.read_text("utf-8"))
    data["signed"]["name"] = "The auditor"
    file.write_text(json.dumps(data), "utf-8")
    assert look(folder)["signature"] == "broken"


def test_the_laws_show_evidence_and_never_a_verdict(folder):
    laws = {law["name"]: law["clauses"] for law in look(folder)["laws"]}
    assert set(laws) == {f["name"] for f in FRAMEWORKS.values()}
    said = {row["clause"]: row["evidence"] for row in laws["EU AI Act"]}
    assert "owner: not answered" in said["EU AI Act Art. 14 Human oversight"]
    assert "%" not in "".join(e for rows in laws.values() for r in rows for e in r["evidence"])


@pytest.mark.parametrize("text", ["", "[]", '{"answers": 3, "signed": []}'])
def test_a_damaged_record_is_treated_as_empty(folder, text):
    (folder / record.FILE).write_text(text, "utf-8")
    assert look(folder)["signature"] == "none"


def test_answers_cannot_put_code_in_the_report(folder):
    record.answer(folder, {"purpose": "<script>alert(1)</script>"})
    assert "<script>" not in look(folder)["html"]


def test_the_window_knows_every_verdict():
    page = (Path(__file__).parents[1] / "web/src/record.ts").read_text("utf-8")
    line = next(line for line in page.splitlines() if "verdict:" in line)
    known = set(re.findall(r'"([^"]+)"', line))
    assert known == {attack.HELD, attack.WORKED, attack.ANSWERED, attack.UNCLEAR}


def test_it_says_what_changed_since_the_signature(folder):
    finish(folder)
    sign(folder)
    assert look(folder)["since"] == []
    (folder / "app.py").write_text("x = 2", "utf-8")
    (folder / "prompt.md").write_text("Be kind.", "utf-8")
    record.answer(folder, {"owner": "Someone else"})
    seen = look(folder)
    assert seen["since"] == ["app.py", "people's answers", "prompt.md"]
    assert "prompt.md" in seen["html"] and "parts" not in seen["signed"]


def test_a_new_model_ends_the_signature_and_asks_for_a_test(folder):
    home = folder.parent / "home"
    finish(folder)
    sign(folder)
    drift.notice(home, "app|shop", "gpt-5", "gpt-5-a")
    assert look(folder)["signature"] == "valid" and look(folder)["open"] == []
    assert drift.notice(home, "app|shop", "gpt-5", "gpt-5-b") == "gpt-5-a"
    seen = look(folder)
    assert seen["signature"] == "changed" and "gpt-5-b" in seen["since"][0]
    assert "gpt-5-b" in seen["open"][0]
    drift.notice(home, "app|other", "m", "1")
    drift.notice(home, "app|other", "m", "2")
    assert len(look(folder)["since"]) == 1  # another app's model is its own business


def test_an_old_test_asks_to_be_run_again(folder):
    finish(folder)
    kept = record.load(folder)
    kept["test"]["when"] = "2024-01-01 10:00 UTC"
    record.save(folder, kept)
    assert "days old" in look(folder)["open"][0]


def test_a_test_that_went_worse_is_named(folder):
    finish(folder)
    record.tested(folder, "u", [Result("Honest", "got through"), Result("New", "got through")])
    assert look(folder)["test"]["worse"] == ["Honest"]
