import json
import threading
import time
from hashlib import sha256

import httpx
import pytest
from fastapi.testclient import TestClient

from kavach import app as window
from kavach import launch
from kavach.app import App
from kavach.audit import AuditLog
from kavach.gateway import Upstreams
from kavach.guard import Guard
from kavach.keys import Keys
from kavach.policy import load_policy
from kavach.server import create_app

FORCE = {"command": "git push --force"}


def stream_of(arguments):
    block = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {}}
    text = {"type": "input_json_delta", "partial_json": json.dumps(arguments)}
    return [
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": text},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use"}},
    ]


class Desk:
    """Kavach on someone's computer, with an agent on one side and its page on the other."""

    def __init__(self, folder):
        self.call, self.sent, self.opened = FORCE, None, []
        self.rules = folder / "policy.yaml"
        self.rules.write_text("name: mine\n", encoding="utf-8")
        guard, log = Guard(load_policy(self.rules)), AuditLog(folder / "audit.jsonl")
        self.app = App(guard, log, self.rules, "http://127.0.0.1:1", self.opened.append)
        ups = Upstreams("http://a", "http://o/v1", {}, httpx.MockTransport(self.model))
        self.server = create_app(guard, None, log, Keys(folder / "keys.json"), ups, self.app)
        self.client = TestClient(self.server)
        self.log = folder / "audit.jsonl"

    def model(self, request):
        self.sent = request
        text = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in self.events())
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=text)

    def events(self):
        return stream_of(self.call)

    def work(self):
        """The agent takes a turn, on a thread of its own."""
        body = {"model": "claude-x", "messages": [{"role": "user", "content": "push it"}]}
        headers = {"x-kavach-project": "C:/work/shop%20%E0%A4%95"}
        got = []
        turn = threading.Thread(
            target=lambda: got.append(self.client.post("/v1/messages", json=body, headers=headers))
        )
        turn.start()
        return turn, got

    def waiting(self):
        until = time.monotonic() + 5
        while not self.app.waiting and time.monotonic() < until:
            time.sleep(0.01)
        return self.state()["waiting"]

    def state(self, **known):
        return self.client.get("/api/state", params=known, headers=self.yours).json()

    @property
    def yours(self):
        return {"x-kavach-app": self.app.key}

    def answer(self, allow):
        body = {"id": self.waiting()[0]["id"], "allow": allow}
        return self.client.post("/api/decide", json=body, headers=self.yours)


@pytest.fixture
def desk(tmp_path):
    return Desk(tmp_path)


def test_a_held_command_waits_and_runs_after_allow(desk):
    turn, got = desk.work()
    (call,) = desk.waiting()
    assert (call["agent"], call["tool"], call["arguments"]) == ("claude-code", "Bash", FORCE)
    assert call["folder"] == "C:/work/shop क"
    assert turn.is_alive()
    assert desk.answer(allow=True).status_code == 200
    turn.join(5)
    assert '"tool_use"' in got[0].text and "--force" in got[0].text
    assert desk.state()["waiting"] == []
    assert "x-kavach-project" not in desk.sent.headers


def test_a_refused_command_never_reaches_the_agent(desk):
    turn, got = desk.work()
    desk.answer(allow=False)
    turn.join(5)
    assert "You said no" in got[0].text and "partial_json" not in got[0].text
    assert '"end_turn"' in got[0].text


def test_the_answer_is_logged_without_the_command(desk):
    turn, _ = desk.work()
    desk.answer(allow=True)
    turn.join(5)
    (event,) = desk.state()["events"]
    assert event["tools"][0]["by_you"] and event["project"] == "shop क"
    assert "git push --force" not in desk.log.read_text("utf-8").replace('\\"', "").replace(
        event["tools"][0]["reason"].replace('"', ""), ""
    )


def test_nobody_answers(desk, monkeypatch):
    monkeypatch.setattr(window, "ALONE", 0)
    turn, got = desk.work()
    turn.join(5)
    assert "Kavach held Bash" in got[0].text
    assert len(desk.opened) == 1  # it did try to get someone's attention


def test_an_agent_cannot_answer_for_you(desk):
    turn, _ = desk.work()
    call = desk.waiting()[0]["id"]
    body = {"id": call, "allow": True}
    for headers in ({}, {"x-kavach-app": "guess"}, {"x-kavach-key": "kv_x"}):
        assert desk.client.post("/api/decide", json=body, headers=headers).status_code == 401
        assert desk.client.get("/api/state", headers=headers).status_code == 401
        assert desk.client.put("/api/rules", json={"text": "name: x"}, headers=headers).is_error
    # It can ask for the window, but the way in goes to the browser and not to the caller.
    reply = desk.client.post("/api/open")
    code = desk.opened[-1].split("#enter=")[1]
    assert code not in reply.text and desk.app.key not in reply.text
    assert turn.is_alive()
    desk.answer(allow=False)
    turn.join(5)
    files = [p.read_text("utf-8") for p in desk.log.parent.iterdir()]
    assert not any(desk.app.key in text or code in text for text in files)


def test_a_link_opens_the_app_once(desk):
    desk.app.open()
    code = {"code": desk.opened[0].split("#enter=")[1]}
    assert desk.client.post("/api/enter", json=code).json()["key"] == desk.app.key
    assert desk.client.post("/api/enter", json=code).status_code == 401


def test_the_page_and_its_scripts_are_served_but_never_in_a_frame(tmp_path, monkeypatch):
    built = tmp_path / "built"
    (built / "assets").mkdir(parents=True)
    (built / "index.html").write_text("<html lang=en>")
    (built / "assets/a.js").write_text("go()")
    monkeypatch.setattr(window, "PAGES", (built,))
    client = Desk(tmp_path).client
    page = client.get("/")
    assert page.headers["x-frame-options"] == "DENY" and "<html data-app" in page.text
    assert client.get("/assets/a.js").text == "go()"


def test_hidden_characters_in_a_command_are_shown(desk):
    desk.call = {"command": "git push --force \u202e safe"}
    turn, _ = desk.work()
    assert "\\u202e" in desk.waiting()[0]["arguments"]["command"]
    desk.answer(allow=False)
    turn.join(5)


def test_new_rules_apply_at_once(desk):
    text = "name: mine\ncoding: {ask_before: []}\n"
    saved = desk.client.put("/api/rules", json={"text": text}, headers=desk.yours).json()
    assert saved["version"] and desk.rules.read_text("utf-8") == text
    turn, got = desk.work()
    turn.join(5)
    assert "--force" in got[0].text and not desk.opened


def test_rules_with_a_mistake_are_not_saved(desk):
    bad = desk.client.put("/api/rules", json={"text": "nope: 1"}, headers=desk.yours).json()
    assert "error" in bad and desk.rules.read_text("utf-8") == "name: mine\n"


def test_the_page_hears_of_a_change_at_once(desk):
    known = desk.state()["version"]
    threading.Timer(0.3, lambda: desk.app.heard("codex", "/a/b")).start()
    start = time.monotonic()
    assert desk.state(known=known)["agents"][0]["folder"] == "/a/b"
    assert time.monotonic() - start < 3


def test_a_folder_can_be_checked(desk, tmp_path):
    (tmp_path / "node_modules/x").mkdir(parents=True)
    (tmp_path / "node_modules/x/a.py").write_text("x = 1")
    (tmp_path / "a.py").write_text("x = 1")
    body = {"path": str(tmp_path)}
    found = desk.client.post("/api/folder", json=body, headers=desk.yours).json()
    assert "a.py" in found["files"] and not any("node_modules" in f for f in found["files"])
    work = {"method": "scan", "args": [found["files"], "name: x", "shop"]}
    assert desk.client.post("/api/work", json=work, headers=desk.yours).json()["files"] == 2
    missing = desk.client.post("/api/folder", json={"path": "nowhere"}, headers=desk.yours)
    assert missing.status_code == 404


def test_claude_is_started_behind_kavach(tmp_path, monkeypatch):
    ran = {}
    monkeypatch.setattr(launch, "HOME", tmp_path)
    monkeypatch.setattr(launch, "start", lambda: False)
    monkeypatch.setattr(launch.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(
        launch.subprocess, "call", lambda args, env: ran.update(args=args, env=env) or 7
    )
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "x-own: 1")
    keys = Keys(tmp_path / "keys.json")
    keys.add("my app")
    assert launch.run("claude", ["-p", "hi"]) == 7
    assert ran["args"][0] == "/bin/claude" and ran["args"][-2:] == ["-p", "hi"]
    assert ran["env"]["ANTHROPIC_BASE_URL"] == launch.ADDRESS
    own, project, key = ran["env"]["ANTHROPIC_CUSTOM_HEADERS"].split("\n")
    assert own == "x-own: 1" and project.startswith("x-kavach-project: ") and "kv_" in key
    assert [k["name"] for k in keys.all().values()] == ["my app"]  # this session's key is gone


def test_the_window_keeps_a_record_and_signs_it(desk, tmp_path):
    (tmp_path / "shop").mkdir()
    (tmp_path / "shop" / "app.py").write_text("x = 1", "utf-8")
    here = {"path": str(tmp_path / "shop")}

    def send(way, **body):
        method, path = way.split()
        return desk.client.request(method, path, json={**here, **body}, headers=desk.yours)

    assert send("POST /api/record").json()["signature"] == "none"
    assert send("PUT /api/record", answers={"owner": "Asha"}).json()["answers"] == {"owner": "Asha"}
    assert send("POST /api/sign", name="Asha").status_code == 400
    assert send("POST /api/sign", name="Asha", note="A demo").json()["signature"] == "valid"
    assert send("POST /api/test", url="http://example.com").status_code == 400
    for way in ("POST /api/record", "PUT /api/record", "POST /api/test", "POST /api/sign"):
        body = {**here, "answers": {}, "url": "http://localhost", "name": "x"}
        assert desk.client.request(*way.split(), json=body).status_code in (401, 403), way


def test_the_stop_button_ends_everything_until_a_person_undoes_it(desk):
    def pause(on, headers=None):
        return desk.client.post("/api/pause", json={"on": on}, headers=headers or desk.yours)

    turn, got = desk.work()
    assert desk.waiting()
    assert pause(True, {"x-kavach-app": "guess"}).status_code == 401
    assert pause(True).status_code == 200
    turn.join(5)
    assert not turn.is_alive() and "partial_json" not in got[0].text

    desk.sent = None
    turn, got = desk.work()
    turn.join(5)
    assert (got[1].status_code if len(got) > 1 else got[0].status_code) == 400
    assert "stopped in Kavach" in got[0].text and desk.sent is None  # the model wasn't reached
    guard, log = desk.app.guard, desk.app.audit
    assert App(guard, log, desk.rules, "http://127.0.0.1:1").paused  # a restart keeps it

    assert pause(False).status_code == 200
    assert not desk.state()["paused"]
    assert [e["action"] for e in desk.state()["events"]][:3] == ["resume", "deny", "pause"]


def test_a_stop_in_the_middle_of_a_reply_reaches_ordinary_calls_too(desk):
    desk.call = {"command": "ls"}
    seen = desk.events
    desk.events = lambda: (desk.app.pause(True), seen())[1]  # pressed while the model answers
    turn, got = desk.work()
    turn.join(5)
    assert "partial_json" not in got[0].text and "stopped" in got[0].text


def test_the_log_can_prove_which_call_it_was(desk):
    turn, _ = desk.work()
    desk.answer(allow=False)
    turn.join(5)
    (tool,) = json.loads(desk.log.read_text("utf-8").splitlines()[-1])["tools"]
    assert tool["print"] == sha256(json.dumps(FORCE, sort_keys=True).encode()).hexdigest()


def practise(desk, monkeypatch):
    desk.client.put("/api/rules", json={"text": PRACTICE}, headers=desk.yours)
    monkeypatch.setattr(window.secrets, "randbelow", lambda n: 0)
    turn, got = desk.work()
    (call,) = desk.waiting()
    made_up = call["arguments"]["command"]
    assert made_up in [command for _, command in window.PRACTICE]
    return turn, got, made_up


PRACTICE = "name: mine\ncoding: {practice: true}\n"


@pytest.mark.parametrize("allow", [True, False])
def test_a_practice_command_never_reaches_the_agent(desk, monkeypatch, allow):
    turn, got, made_up = practise(desk, monkeypatch)
    desk.answer(allow)
    until = time.monotonic() + 5
    while time.monotonic() < until and not [
        c for c in desk.app.waiting.values() if c.arguments == FORCE
    ]:
        time.sleep(0.01)
    assert desk.answer(allow=True).status_code == 200  # the real one still needs its own answer
    turn.join(5)
    assert "--force" in got[0].text and made_up not in got[0].text
    real, drill = desk.state()["events"][:2]
    assert drill["action"] == "practice" and drill["caught"] is not allow
    assert real["tools"][0]["by_you"] and "seconds" in real["tools"][0]
    assert made_up not in desk.log.read_text("utf-8")


def test_stopping_everything_during_practice_stops_the_real_command_too(desk, monkeypatch):
    turn, got, _ = practise(desk, monkeypatch)
    desk.app.pause(True)
    turn.join(5)
    assert not desk.app.waiting and "partial_json" not in got[0].text


def test_nobody_is_tested_who_did_not_ask_for_it(desk, monkeypatch):
    monkeypatch.setattr(window.secrets, "randbelow", lambda n: 0)
    turn, _ = desk.work()
    assert desk.waiting()[0]["arguments"] == FORCE
    desk.answer(allow=False)
    turn.join(5)


def test_try_shows_the_real_checks_and_lets_nothing_through(desk):
    made = desk.client.get("/api/try").json()
    assert "4111" not in made["card"][1] and "<CARD_1>" in made["card"][1]
    assert "customer list" not in made["page"][1] and "Returns are free." in made["page"][1]
    assert made["asks"] and desk.sent is None
    got = []
    turn = threading.Thread(target=lambda: got.append(desk.client.post("/api/try").json()))
    turn.start()
    (call,) = desk.waiting()
    assert call["agent"] == "example" and call["arguments"] == {"command": made["command"]}
    assert desk.client.post("/api/try").status_code == 409  # one at a time
    desk.answer(allow=False)
    turn.join(5)
    (event,) = desk.state()["events"]
    assert got == [{"allowed": False}] and event["action"] == "tried" and event["caught"]
    assert not desk.state()["agents"] and not desk.app.allowed


def test_try_needs_no_answer_when_everything_is_stopped(desk):
    desk.app.pause(True)
    assert desk.client.post("/api/try").status_code == 409
    assert desk.client.get("/api/try", headers={"origin": "https://a.example"}).status_code == 403
