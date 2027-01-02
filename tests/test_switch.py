import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from kavach import VERSION, __main__, launch, locked, switch
from kavach.keys import Keys
from kavach.own import CONTROLS, touches
from kavach.switch import script
from kavach.switch.claude import SETTINGS

PACKAGE = """{
  "name": "shop",
  "scripts": { "dev": "PORT=3000 next dev && echo \\"bye\\"", "build": "next build" },
  "dependencies": {"openai": "^4.0.0"}
}
"""


@pytest.fixture
def shop(tmp_path, monkeypatch):
    monkeypatch.setattr(launch, "HOME", tmp_path / "home")
    found = {"claude": "claude", "python": sys.executable}
    monkeypatch.setattr(switch.shutil, "which", found.get)
    monkeypatch.setattr(script, "python_word", lambda: "python")
    monkeypatch.setattr(switch.cursor, "versions", list)
    monkeypatch.setattr(switch.Path, "home", lambda: tmp_path / "me")
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    folder = tmp_path / "shop"
    (folder / ".git/info").mkdir(parents=True)
    (folder / "package.json").write_text(PACKAGE, newline="")
    (folder / "chat.js").write_text('import OpenAI from "openai";\n')
    return folder


def turn(way, folder, **more):
    given = {"yes": True, "team": False, "path": str(folder), **more}
    return way(SimpleNamespace(**given))


def test_on_guards_plain_claude_and_the_app_and_off_takes_it_back(shop, capsys):
    assert turn(switch.on, shop) == 0
    settings = json.loads((shop / SETTINGS).read_text())
    assert settings["env"]["ANTHROPIC_BASE_URL"] == launch.ADDRESS
    assert "x-kavach-project: " in settings["env"]["ANTHROPIC_CUSTOM_HEADERS"]
    assert settings["hooks"]["SessionStart"][0]["hooks"][0]["command"].endswith("-m kavach up")
    scripts = json.loads((shop / "package.json").read_text())["scripts"]
    assert scripts["dev"] == "python -m kavach run npm run dev:unguarded --"
    assert scripts["dev:unguarded"] == 'PORT=3000 next dev && echo "bye"'
    assert ".claude/settings.local.json" in (shop / ".git/info/exclude").read_text()
    assert switch.projects() == [
        {"folder": str(shop), "claude": True, "cursor": False, "app": True, "whole": True}
    ]
    assert turn(switch.on, shop) == 0  # twice changes nothing more
    assert json.loads((shop / SETTINGS).read_text()) == settings
    assert (shop / "package.json").read_text().count(":unguarded") == 2

    assert turn(switch.off, shop) == 0
    assert (shop / "package.json").read_text() == PACKAGE
    assert not (shop / ".claude").exists() and switch.projects() == []
    assert turn(switch.off, shop) == 0 and "isn't on" in capsys.readouterr().out


def test_what_someone_already_set_stays(shop):
    file = shop / SETTINGS
    file.parent.mkdir()
    own = {
        "env": {"A": "1", "ANTHROPIC_CUSTOM_HEADERS": "x-team: blue"},
        "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo hi"}]}]},
        "permissions": {"allow": ["Bash(ls)"]},
    }
    file.write_text(json.dumps(own))
    turn(switch.on, shop)
    now = json.loads(file.read_text())
    assert now["env"]["ANTHROPIC_CUSTOM_HEADERS"].startswith("x-team: blue\nx-kavach-project")
    assert len(now["hooks"]["SessionStart"]) == 2 and now["permissions"] == own["permissions"]
    turn(switch.off, shop)
    assert json.loads(file.read_text()) == own


@pytest.mark.parametrize(
    "text", ['{"env": {"ANTHROPIC_BASE_URL": "https://proxy.example"}}', "{ // mine\n}", "[]"]
)
def test_other_settings_are_never_written_over(shop, text, capsys):
    file = shop / SETTINGS
    file.parent.mkdir()
    file.write_text(text)
    turn(switch.on, shop)
    assert file.read_text() == text
    assert "left it alone" in capsys.readouterr().out


def test_with_keys_in_use_the_project_gets_its_own_and_gives_it_back(shop):
    keys = Keys(launch.HOME / "keys.json")
    keys.add("mine")
    turn(switch.on, shop)
    turn(switch.on, shop)
    assert len(keys.all()) == 2
    headers = json.loads((shop / SETTINGS).read_text())["env"]["ANTHROPIC_CUSTOM_HEADERS"]
    assert keys.owner(headers.split("x-kavach-key: ")[1]).startswith("shop ")
    turn(switch.off, shop)
    assert [k["name"] for k in keys.all().values()] == ["mine"]


def test_nothing_changes_without_a_yes(shop, capsys):
    assert turn(switch.on, shop, yes=False) == 2  # no terminal to answer in
    assert not (shop / ".claude").exists() and (shop / "package.json").read_text() == PACKAGE
    assert "--yes" in capsys.readouterr().out


def test_a_change_behind_its_back_shows(shop, capsys):
    turn(switch.on, shop)
    (shop / "package.json").write_text(PACKAGE)
    assert switch.projects()[0]["whole"] is False
    switch.status(None)
    assert "isn't fully guarded" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("name", "code", "command"),
    [
        ("main.py", "import openai\nfrom fastapi import FastAPI\napi = FastAPI()\n",
         ["uvicorn", "main:api", "--reload"]),
        ("ui.py", "import streamlit as st\nimport openai\n", ["streamlit", "run", "ui.py"]),
        ("bot.py", "import anthropic\nif __name__ == '__main__': 1\n", ["python", "bot.py"]),
    ],
)  # fmt: skip
def test_a_python_app_only_needs_kavach_run(shop, name, code, command):
    (shop / "package.json").unlink()
    (shop / "chat.js").unlink()
    (shop / name).write_text(code)
    turn(switch.on, shop)
    assert switch.remembered(shop) == command


def test_the_script_that_hosts_run_is_never_changed(shop):
    package = PACKAGE.replace('"dev"', '"start"')
    (shop / "package.json").write_text(package)
    turn(switch.on, shop)
    assert (shop / "package.json").read_text() == package
    assert switch.remembered(shop) == ["npm", "run", "start"]


def test_a_folder_without_ai_is_left_alone(shop, monkeypatch, capsys):
    monkeypatch.setattr(switch.shutil, "which", lambda name: None)
    (shop / "chat.js").unlink()
    plain = PACKAGE.replace("openai", "react")
    (shop / "package.json").write_text(plain, newline="")
    assert turn(switch.on, shop) == 1
    assert (shop / "package.json").read_text() == plain and not launch.HOME.exists()


def test_claude_code_that_goes_through_another_proxy_is_left_alone(shop, monkeypatch, capsys):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example")
    assert turn(switch.on, shop) == 0
    assert not (shop / SETTINGS).exists() and "proxy.example" in capsys.readouterr().out


def test_kavach_never_takes_itself_for_someones_proxy(shop, monkeypatch):
    """Claude Code wakes Kavach with Kavach's own address in its settings."""
    given = []

    class Server:
        def __init__(self, command, env, **_):
            given.append(env)

        poll = staticmethod(lambda: None)

    monkeypatch.setattr(launch.subprocess, "Popen", Server)
    monkeypatch.setattr(launch, "_agree", lambda rules: None)
    for address, kept in (
        (launch.ADDRESS, None),
        (f"http://localhost:{launch.PORT}/", None),
        ("https://proxy.example", "https://proxy.example"),
    ):
        answers = iter([False, True])
        monkeypatch.setattr(launch, "_running", lambda left=answers: next(left))
        monkeypatch.setenv("ANTHROPIC_BASE_URL", address)
        monkeypatch.delenv("KAVACH_ANTHROPIC_UPSTREAM", raising=False)
        assert launch.start()
        assert given[-1].get("KAVACH_ANTHROPIC_UPSTREAM") == kept


def test_a_team_gets_rules_and_a_check_that_work(shop):
    from kavach.policy import load_policy

    turn(switch.on, shop, team=True)
    assert load_policy(shop / "policy.yaml").scan.fail_on == "high"
    assert "Tushar-exists/Kavach@" in (shop / switch.WORKFLOW).read_text()
    (shop / "policy.yaml").write_text("name: ours\n")
    turn(switch.on, shop, team=True)
    assert (shop / "policy.yaml").read_text() == "name: ours\n"


def test_an_agent_cannot_switch_it_off():
    for command in ("kavach off", "python -m kavach off .", "kavach  up"):
        assert touches({"command": command}, [command], False) == CONTROLS


def test_words_people_try_first(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["kavach", "statsu"])
    assert __main__.main() == 2
    said = capsys.readouterr().out
    assert "Did you mean kavach status?" in said and "kavach on" in said


def test_on_names_every_file_it_changes_and_who_shares_it(shop, capsys):
    turn(switch.on, shop, yes=False)
    said = capsys.readouterr().out
    assert ".claude/settings.local.json" in said and "only on this computer" in said
    assert "package.json" in said and "npm run dev:unguarded" in said
    turn(switch.on, shop)
    said = capsys.readouterr().out
    assert "close it and open it again" in said and "kavach try" in said and "#docs/online" in said


def test_uninstall_takes_everything_back_everywhere(shop, tmp_path, monkeypatch, capsys):
    stopped = []
    monkeypatch.setattr(launch, "stop", lambda: stopped.append(True))
    (shop / ".env").write_text("OPENAI_API_KEY=sk-made-up-key-0123456789\n")
    gone = tmp_path / "gone"
    gone.mkdir()
    (gone / "package.json").write_text(PACKAGE, newline="")
    turn(switch.on, shop)
    turn(switch.on, gone)
    locked.lock(launch.HOME, shop)
    for file in gone.rglob("*"):
        if file.is_file():
            file.unlink()
    (gone / ".claude").rmdir()
    gone.rmdir()
    assert switch.uninstall(SimpleNamespace(yes=False)) == 2 and switch.claude.is_on(shop)
    assert switch.uninstall(SimpleNamespace(yes=True)) == 0
    assert (shop / "package.json").read_text() == PACKAGE and not switch.claude.is_on(shop)
    assert "sk-made-up-key-0123456789" in (shop / ".env").read_text()
    assert not switch.known() and stopped
    assert "pip uninstall kavach" in capsys.readouterr().out


def test_uninstall_says_when_a_key_is_still_put_away(shop, monkeypatch, capsys):
    monkeypatch.setattr(launch, "stop", lambda: None)
    (shop / ".env").write_text("OPENAI_API_KEY=sk-made-up-key-0123456789\n")
    locked.lock(launch.HOME, shop)
    assert switch.uninstall(SimpleNamespace(yes=True)) == 1
    assert "pip uninstall" not in capsys.readouterr().out


def run(monkeypatch, *words):
    monkeypatch.setattr(sys, "argv", ["kavach", *words])
    return __main__.main()


def test_scan_agrees_with_on(shop, monkeypatch, capsys):
    (shop / "chat.js").write_text('import OpenAI from "openai";\nconst ai = new OpenAI();\n')
    run(monkeypatch, "scan", str(shop))
    assert "KV-SCAN-03" in capsys.readouterr().out
    turn(switch.on, shop)
    capsys.readouterr()
    run(monkeypatch, "scan", str(shop))
    assert "KV-SCAN-03" not in capsys.readouterr().out


def test_commands_answer_instead_of_crashing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert run(monkeypatch, "scan") == 0
    assert "nothing to check" in capsys.readouterr().out
    assert run(monkeypatch, "check", "My card is 4111 1111 1111 1111") == 0
    assert "<CARD_1>" in capsys.readouterr().out
    assert run(monkeypatch, "verify", "nope.jsonl") == 2


def test_the_docs_name_this_version_and_only_real_commands():
    root = Path(__file__).parent.parent
    pages = [root / "README.md", *(root / "docs").glob("*.md")]
    text = "\n".join(page.read_text("utf-8") for page in pages if page.name != "DESIGN.md")
    assert set(re.findall(r"kavach-(\d+\.\d+\.\d+)-py3", text)) == {VERSION}
    named = set(re.findall(r"(?:`|^)(?:python -m )?kavach ([a-z]+)", text, re.M))
    main = Path(__main__.__file__).read_text("utf-8")
    known = set(re.findall(r'(?:command\(|^        \()"([a-z]+)"', main, re.M))
    assert named and named <= known | {"run", "claude", "codex"}
