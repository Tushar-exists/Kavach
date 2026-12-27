import json

import httpx
import pytest

from kavach import locked
from kavach.spending import Under, add

from .test_apps import Shop

ENV = (
    '# mine\r\nOPENAI_API_KEY="sk-real-1"\r\n'
    "export ANTHROPIC_API_KEY=sk-ant-2 # note\r\nPORT=3000\r\n"
)


@pytest.fixture
def shop(tmp_path):
    folder = tmp_path / "shop"
    folder.mkdir()
    (folder / ".env").write_bytes(ENV.encode())
    return folder


def test_the_file_keeps_a_stand_in_and_gets_the_real_key_back(shop, tmp_path):
    assert locked.loose(shop) == [".env"]
    assert locked.lock(tmp_path, shop) == [".env"]
    text = (shop / ".env").read_bytes().decode()
    assert "sk-" not in text and text.count("kv_") == 2 and "# note\r\nPORT=3000\r\n" in text
    assert not locked.loose(shop) and not locked.lock(tmp_path, shop)
    assert locked.unlock(tmp_path, shop) == [".env"]
    assert (shop / ".env").read_bytes().decode() == ENV
    assert json.loads((tmp_path / "locked.json").read_text()) == {}


def test_a_stand_in_works_only_through_kavach_for_its_own_app(shop, tmp_path):
    kavach = Shop(tmp_path)
    (tmp_path / "apps.json").write_text('{"shop": {}, "other": {}}')
    locked.lock(tmp_path, shop)
    stand_in = next(iter(json.loads((tmp_path / "locked.json").read_text())))
    body = {"model": "gpt-5", "messages": [{"role": "user", "content": "hi"}]}

    def post(app):
        path = f"/app/{app}/v1/chat/completions"
        return kavach.client.post(path, json=body, headers={"authorization": f"Bearer {stand_in}"})

    assert post("shop").status_code == 200
    assert kavach.sent[-1].headers["authorization"] == "Bearer sk-real-1"
    assert post("other").status_code == 401 and len(kavach.sent) == 1
    assert "sk-real" not in kavach.log.read_text("utf-8")


def test_many_requests_at_once_cant_pass_the_limit(tmp_path):
    running, body = Under(), {"max_tokens": 1000, "messages": "x" * 4000}
    passed = [g for _ in range(50) if (g := running.enter(tmp_path, "a", body, 1000)) is not None]
    assert len(passed) == 5
    for guess in passed:
        running.leave("a", guess)
    assert running.enter(tmp_path, "a", body, 1000) is not None
    add(tmp_path, "b", 1000)
    assert running.enter(tmp_path, "b", body, 1000) is None


def test_a_failed_request_gives_its_share_back(tmp_path):
    shop = Shop(tmp_path, "spending: {daily_tokens: 100}\n")
    shop.reply = httpx.Response(500, json={"error": "x"})
    for _ in range(30):
        answer = shop.chat({"role": "user", "content": "hello " * 20}, max_tokens=500)
        assert answer.status_code == 500
