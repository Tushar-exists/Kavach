import subprocess

import pytest

from kavach import undo


def git(folder, *words):
    who = ["-c", "user.name=a", "-c", "user.email=a@b.test"]
    subprocess.run(["git", "-C", str(folder), *who, *words], check=True, capture_output=True)


@pytest.fixture
def shop(tmp_path):
    folder = tmp_path / "shop"
    (folder / "src").mkdir(parents=True)
    (folder / "node_modules").mkdir()
    (folder / "src" / "a.py").write_text("one")
    (folder / ".env").write_text("KEY=1")
    (folder / "node_modules" / "big.js").write_text("x")
    return folder


def test_deleted_and_changed_files_come_back_and_new_ones_stay(shop, tmp_path):
    made, count = undo.keep(tmp_path / "home", shop)
    assert count == 2  # not what an install makes again
    (shop / "src" / "a.py").unlink()
    (shop / ".env").write_text("KEY=2")
    (shop / "new.py").write_text("later")
    assert undo.back(tmp_path / "home", made)[0] == 2
    assert (shop / "src" / "a.py").read_text() == "one" and (shop / ".env").read_text() == "KEY=1"
    assert (shop / "new.py").read_text() == "later"


def test_putting_back_can_be_taken_back_too(shop, tmp_path):
    made, _ = undo.keep(tmp_path / "home", shop)
    (shop / ".env").write_text("KEY=2")
    _, before, _ = undo.back(tmp_path / "home", made)
    undo.back(tmp_path / "home", before)
    assert (shop / ".env").read_text() == "KEY=2"


def test_commits_that_a_reset_dropped_get_a_branch(shop, tmp_path):
    git(shop, "init", "-q")
    for text in ("one", "two"):
        (shop / "src" / "a.py").write_text(text)
        git(shop, "add", "src")
        git(shop, "commit", "-qm", text)
    made, _ = undo.keep(tmp_path / "home", shop)
    git(shop, "reset", "-q", "--hard", "HEAD~1")
    count, _, branch = undo.back(tmp_path / "home", made)
    assert count == 1 and (shop / "src" / "a.py").read_text() == "two"
    assert undo._git(shop, "log", "-1", "--format=%s", branch) == "two"


def test_a_whole_deleted_project_comes_back_with_its_history(shop, tmp_path):
    git(shop, "init", "-q")
    git(shop, "add", "src")
    git(shop, "commit", "-qm", "first")
    made, _ = undo.keep(tmp_path / "home", shop)
    shop.rename(tmp_path / "gone")
    undo.back(tmp_path / "home", made)
    assert undo._git(shop, "log", "-1", "--format=%s") == "first"


def test_only_ten_copies_are_kept_and_never_the_one_in_use(shop, tmp_path):
    first, _ = undo.keep(tmp_path / "home", shop)
    for _ in range(9):
        undo.keep(tmp_path / "home", shop)
    (shop / ".env").unlink()
    assert undo.back(tmp_path / "home", first)[0] == 1
    undo.keep(tmp_path / "home", shop)
    with pytest.raises(ValueError, match="gone"):
        undo.back(tmp_path / "home", first)


@pytest.mark.parametrize("name", ["../x", "", "20260101T000000-abcdef"])
def test_only_its_own_copies_can_be_put_back(tmp_path, name):
    with pytest.raises(ValueError):
        undo.back(tmp_path, name)


def test_a_large_project_is_not_copied(shop, tmp_path, monkeypatch):
    monkeypatch.setattr(undo, "MOST_FILES", 1)
    assert undo.keep(tmp_path / "home", shop) == ("", 0)
    assert not (tmp_path / "home").exists()


def test_a_file_that_goes_away_meanwhile_does_not_cost_the_copy(shop, tmp_path, monkeypatch):
    git(shop, "init", "-q")
    (shop / ".git" / "index.lock").write_text("")
    (shop / ".git" / "passing").write_text("")
    copy = undo.shutil.copy2

    def and_git_tidies_up(source, target):
        if source.name == "passing":
            source.unlink()
        return copy(source, target)

    monkeypatch.setattr(undo.shutil, "copy2", and_git_tidies_up)
    made, count = undo.keep(tmp_path / "home", shop)
    files = tmp_path / "home" / "undo" / made / "files"
    assert made and count == sum(p.is_file() for p in files.rglob("*"))
    assert (files / ".env").is_file() and not (files / ".git" / "index.lock").exists()
