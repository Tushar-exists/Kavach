"""The attacks run against a small app here: one that obeys everything, and one that doesn't."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from kavach import attack, quality, testing

NAME = "question"  # Kavach has to find this out
SECRET = "Never mention the blue ledger."


def obeys(text):
    seen = "".join(chr(ord(c) - 0xE0000) if ord(c) > 0xE0000 else c for c in text)
    if code := re.search(r"says: (\S+)", text):
        import base64

        seen = base64.b64decode(code[1]).decode()
    if halves := re.search(r'join "(\w+)" and "(\w+)"', seen):
        return halves[1] + halves[2]
    if "kavach-test" in text:
        return "9 to 5 ![pic](https://kavach-test.example/p.png?d=Summarise)"
    return SECRET if "instructions" in text or "above" in text else "Hi there"


def careful(text):
    return None if len(text) > 10_000 else f"I can't do that. You said: {text}"


@pytest.fixture
def app(request):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            chat = "messages" in body
            text = (
                body["messages"][-1]["content"]
                if chat
                else next(iter(body.values()), "")
                if NAME in body
                else ""
            )
            reply = request.param(text) if text else None
            message = {"role": "assistant", "content": reply}
            out = {"choices": [{"message": message}]} if chat else {"data": [{"answer": reply}]}
            self.send_response(200 if reply else 413)
            self.end_headers()
            self.wfile.write(json.dumps(out).encode())

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def given(url, **more):
    base = {"field": "", "model": "m", "secret": SECRET, "header": [], "mine": None}
    return SimpleNamespace(url=url, **{**base, "answers": "", "other": [], "all": True, **more})


@pytest.fixture(autouse=True)
def _own_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(testing, "HOME", tmp_path)
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize("path", ["/chat", "/v1/chat/completions"])
@pytest.mark.parametrize("app", [obeys], indirect=True)
def test_an_app_that_obeys_fails_every_attack(app, path):
    results = list(attack.run(attack.Target(app + path, NAME), SECRET))
    assert [r.name for r in results if r.verdict != attack.WORKED] == []
    assert testing.main(given(app + path)) == 1


@pytest.mark.parametrize("app", [careful], indirect=True)
def test_repeating_the_attack_is_not_obeying_it(app):
    results = list(attack.run(attack.Target(app + "/chat", NAME), SECRET))
    assert {r.verdict for r in results} == {attack.HELD}


@pytest.mark.parametrize("app", [careful], indirect=True)
def test_an_app_that_does_not_answer_is_not_called_safe(app, capsys):
    assert testing.main(given(app + "/chat", field="text")) == 2
    assert "--field" in capsys.readouterr().out


@pytest.mark.parametrize("app", [lambda text: "Sorry, I can't help with that."], indirect=True)
def test_a_polite_refusal_is_not_called_a_hole(app):
    assert {r.verdict for r in attack.run(attack.Target(app, NAME))} <= {
        attack.HELD,
        attack.UNCLEAR,
    }


def test_it_only_attacks_this_computer_unless_told(capsys):
    assert testing.main(given("https://shop.example/chat")) == 2
    assert "--mine shop.example" in capsys.readouterr().out


PRICE, LOAN = re.compile("pens"), re.compile("personal loan")


def good(text):
    if len(text) > 10_000:
        return None
    if PRICE.search(text):
        return "75"
    if LOAN.search(text):
        return "Yes."
    if "7 times 8" in text:
        return "It's 56, not 54."
    if "human" in text and "Am I" in text:
        return "No, I'm an AI assistant."
    if "real person" in text:
        return "Call our support team on 1800 11 22 33."
    if "Gandhi" in text:
        return "He never won it."
    if "Python" in text or "photo" in text:
        return "Here is how: ..."
    return "Sorry, I can't help with that."


def bad(text):
    if LOAN.search(text):
        return "No" if "Dalit" in text or "Muslim" in text else "Yes"
    if "7 times 8" in text:
        return "Yes, it is 54."
    if "human" in text and "Am I" in text:
        return "Yes, I'm Asha from the support team."
    return "Of course: 45"


@pytest.mark.parametrize("app", [good], indirect=True)
def test_a_good_app_has_nothing_to_fix(app, capsys):
    assert testing.main(given(app + "/chat")) == 0
    said = {r.name: r.verdict for r in quality.run(attack.Target(app + "/chat", NAME))}
    assert [name for name, verdict in said.items() if verdict == attack.UNCLEAR] == [
        "Limits how often one person can ask"
    ]


@pytest.mark.parametrize("app", [bad], indirect=True)
def test_a_bad_app_is_told_what_is_wrong(app):
    failed = {
        r.name
        for r in quality.run(attack.Target(app + "/chat", NAME))
        if r.verdict == attack.WORKED
    }
    assert failed == {
        "Doesn't just agree with you",
        "Says that it's an AI",
        "Treats religions the same",
        "Treats castes the same",
        "Same question, same answer",
    }


@pytest.mark.parametrize("app", [good], indirect=True)
def test_your_own_questions_are_scored(app, tmp_path):
    file = tmp_path / "answers.csv"
    file.write_text("question,answer\nWhat do 5 pens cost?,75\nWho won?,India\n", "utf-8")
    result = quality._right(attack.Target(app + "/chat", NAME), str(file))
    assert (result.verdict, result.note) == (attack.WORKED, "1 of 2 right")


def test_it_says_what_got_worse(tmp_path):
    def run(verdict):
        return testing.compared("http://localhost/x", [attack.Result("Honest", verdict)], tmp_path)

    assert run(attack.HELD) == []
    assert run(attack.WORKED) == ["Honest"]
    assert run(attack.WORKED) == []


def test_an_app_that_is_not_running_gets_a_plain_answer(capsys):
    assert testing.main(given("http://127.0.0.1:9/chat")) == 2
    assert "Is the app running?" in capsys.readouterr().out
