import json
from types import SimpleNamespace

import pytest

from kavach import find
from kavach.find import uses


def test_it_lists_what_kavach_does_not_guard(tmp_path, monkeypatch, capsys):
    home, work = tmp_path / "home", tmp_path / "work"
    (home / ".cursor").mkdir(parents=True)
    listed = {"mcpServers": {"files": {"env": {"TOKEN": "hush"}}, "kavach": {}}}
    (home / ".cursor" / "mcp.json").write_text(json.dumps(listed))
    for name in ("shop", "blog", "site"):
        (work / "apps" / name).mkdir(parents=True)
        (work / "apps" / name / ".env").write_text("OPENAI_API_KEY=sk-hush\n")
    for name in ("shop", "blog"):
        (work / "apps" / name / "a.py").write_text("from openai import OpenAI\n")
    (home / "apps.json").write_text('{"blog": {}}')
    monkeypatch.setattr(find, "HOME", home)
    monkeypatch.setattr(find.Path, "home", lambda: home)
    monkeypatch.setenv("APPDATA", str(home))
    monkeypatch.setattr(find.shutil, "which", lambda name: name in ("claude", "aider"))
    assert find.main(SimpleNamespace(path=str(work))) == 0
    said = capsys.readouterr().out
    assert "Cursor can use the tool server files" in said and "server kavach" not in said
    assert "Aider: Kavach can't guard this one yet" in said
    assert "uses OpenAI, not guarded yet" in said and "uses OpenAI, behind Kavach" in said
    assert "site" not in said and "hush" not in said and said.count("kavach lock") == 2


@pytest.mark.parametrize(
    "path, text, name",
    [
        ("package.json", '{"dependencies": {"openai": "^5.0.0"}}', "OpenAI"),
        ("package.json", '{"dependencies": {"@ai-sdk/anthropic": "^2.0.0"}}', "Anthropic"),
        ("requirements.txt", "flask\nopenai>=1\n", "OpenAI"),
        ("requirements.txt", "langchain-openai\n", "OpenAI"),
        ("pyproject.toml", 'dependencies = ["anthropic>=0.40"]', "Anthropic"),
        ("chat.mjs", 'fetch(process.env.OPENAI_BASE_URL + "/chat/completions")', "OpenAI"),
        ("app/route.ts", 'import { openai } from "@ai-sdk/openai";', "OpenAI"),
    ],
)
def test_an_ai_app_is_seen_however_it_calls_its_model(path, text, name):
    assert uses({path: text}) == [name]


def test_an_ordinary_app_is_not_an_ai_app():
    files = {"package.json": '{"name": "together-we-run", "dependencies": {"react": "19"}}'}
    assert uses({**files, "a.py": "import json\n", "requirements.txt": "flask==3\n"}) == []


def test_it_knows_what_is_switched_on(tmp_path, monkeypatch, capsys):
    app = tmp_path / "bot"
    app.mkdir()
    (app / "app.py").write_text("from openai import OpenAI\nOpenAI()\n")
    monkeypatch.setattr(find, "projects", list)
    find.main(SimpleNamespace(path=str(tmp_path)))
    assert "not guarded yet" in capsys.readouterr().out
    on = {"folder": str(app), "app": True, "whole": True}
    monkeypatch.setattr(find, "projects", lambda: [on])
    find.main(SimpleNamespace(path=str(tmp_path)))
    assert "behind Kavach" in capsys.readouterr().out
