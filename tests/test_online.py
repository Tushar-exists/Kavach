import json

import pytest

from kavach import __main__, launch, update
from kavach.keys import GIVEN
from tests.test_app import Desk

KEY = "a+long/key/from-the/host="


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv(GIVEN, KEY)
    desk = Desk(tmp_path)
    return desk


def send(server, key):
    body = {"model": "claude-x", "messages": [{"role": "user", "content": "hello"}]}
    return server.client.post("/app/shop/v1/messages", json=body, headers={"x-api-key": key})


def test_only_the_hosts_key_gets_in_and_the_provider_never_sees_it(server, monkeypatch):
    from kavach import gateway

    assert send(server, "sk-ant-someone").status_code == 401
    assert send(server, "").status_code == 401
    assert send(server, KEY).status_code == 401  # there is no real key to use yet
    assert server.sent is None
    real = {"anthropic": "sk-ant-real"}
    old = gateway.Upstreams.headers

    def headers(self, *given):
        self.keys = real
        return old(self, *given)

    monkeypatch.setattr(gateway.Upstreams, "headers", headers)
    assert send(server, KEY).status_code == 200
    assert server.sent.headers["x-api-key"] == "sk-ant-real" and KEY not in str(server.sent.headers)


def test_a_key_that_is_easy_to_guess_stops_the_server(monkeypatch):
    from kavach.server import app_from_env

    monkeypatch.setenv(GIVEN, "secret")
    with pytest.raises(SystemExit, match="easy to guess"):
        app_from_env()


@pytest.mark.parametrize(
    "there, asks_pip, says",
    [("99.0.0", True, "Done"), ("0.0.1", False, "newest"), ("9.9.9/../x", False, "couldn't")],
)
def test_update_only_gets_a_newer_kavach(monkeypatch, capsys, there, asks_pip, says):
    class Answer:
        read = staticmethod(lambda: json.dumps({"version": there}).encode())
        __enter__, __exit__ = lambda self: self, lambda *_: None

    ran = []
    monkeypatch.setattr(update.urllib.request, "urlopen", lambda *a, **k: Answer())
    monkeypatch.setattr(update.subprocess, "call", lambda c: ran.append(c) or 0)
    monkeypatch.setattr(launch, "stop", lambda: 0)
    monkeypatch.setattr(__main__.sys, "argv", ["kavach", "update"])
    __main__.main()
    assert bool(ran) is asks_pip and says in capsys.readouterr().out


def test_a_request_that_comes_back_to_kavach_stops_there(tmp_path):
    desk = Desk(tmp_path)
    desk.call = {"command": "ls"}  # nothing that waits for a person
    body = {"model": "claude-x", "messages": [{"role": "user", "content": "hello"}]}
    assert desk.client.post("/v1/messages", json=body).status_code == 200
    again = {"x-kavach-by": desk.sent.headers["x-kavach-by"]}
    assert desk.client.post("/v1/messages", json=body, headers=again).status_code == 508
    other = {"x-kavach-by": "another-kavach"}  # one Kavach may stand behind another
    assert desk.client.post("/v1/messages", json=body, headers=other).status_code == 200
