import json

import pytest

from kavach.agents import AgentGuard, AgentReview
from kavach.pii import Vault
from kavach.policy import Policy

SCRIPTS = {
    "test": "vitest run",
    "clean": "rm -rf types lib && rm -f src/icons/*.ts",
    "wipe": "rm -rf ../shared",
    "db:reset": 'psql "$DATABASE_URL" -c "DROP TABLE customers"',
    "fresh": "npm run db:reset && npm run seed",
    "predeploy": "git push --force origin main",
    "deploy": "vercel",
}


@pytest.fixture
def ask(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": SCRIPTS}))
    (tmp_path / ".env").write_text("DATABASE_URL=postgres://me:s3cret@db.shop.example:5432/live\n")
    (tmp_path / "ops").mkdir()
    (tmp_path / "ops" / "wipe.sh").write_text("#!/bin/bash\nset -e\nrm -rf ~/projects\n")
    (tmp_path / "ok.sh").write_text("echo hello\nnpm test\n")
    (tmp_path / "Makefile").write_text(
        "all: build\n\tnpm test\nbuild:\n\techo ok\nnuke: down\n\techo done\ndown:\n"
        "\t@terraform destroy -auto-approve\n"
    )
    guard, count = AgentGuard(Policy(name="t")), iter(range(99))

    def judged(command):
        review = AgentReview(Vault([]), folder=tmp_path)
        return guard.judge(str(next(count)), "Bash", {"command": command}, review)

    return judged


@pytest.mark.parametrize(
    "command",
    [
        "npm run db:reset",
        "yarn db:reset",
        "pnpm run fresh",
        "npm run deploy",
        "npm run wipe",
        "bash ops/wipe.sh",
        "./ops/wipe.sh",
        "cd ops && ./wipe.sh",
        "source ops/wipe.sh",
        "make nuke",
        "npm test && npm run db:reset",
    ],
)
def test_the_script_behind_a_command_is_read(ask, command):
    judged = ask(command)
    assert judged.decision == "ask" and judged.shows


@pytest.mark.parametrize(
    "command",
    ["npm test", "npm run clean", "npm run nothing", "bash ok.sh", "make", "make build", "ls ops",
     "bash missing.sh", "cat ops/wipe.sh", "npm install", "bash ../../outside.sh"],
)  # fmt: skip
def test_ordinary_scripts_run(ask, command):
    assert ask(command).decision == "allow"


def test_a_person_sees_the_script_and_the_database_but_no_password(ask):
    shows = ask("npm run db:reset").shows
    assert shows["db:reset in package.json"] == SCRIPTS["db:reset"]
    assert shows["database"] == "db.shop.example/live, from DATABASE_URL in .env"
    assert "s3cret" not in str(shows)
    direct = ask('psql $DATABASE_URL -c "DROP TABLE a"')
    assert direct.shows == {"database": "db.shop.example/live, from DATABASE_URL in .env"}


def test_every_script_on_the_way_is_shown(ask):
    shows = list(ask("npm run fresh").shows)
    assert shows == ["fresh in package.json", "db:reset in package.json", "database"]


def test_scripts_that_call_each_other_end(tmp_path):
    (tmp_path / "package.json").write_text('{"scripts": {"a": "npm run b", "b": "npm run a"}}')
    review = AgentReview(Vault([]), folder=tmp_path)
    judged = AgentGuard(Policy(name="t")).judge("1", "Bash", {"command": "npm run a"}, review)
    assert judged.decision == "allow"
