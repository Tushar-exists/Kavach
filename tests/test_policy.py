import pytest
from pydantic import ValidationError

from kavach.policy import load_policy


def test_version_follows_the_file(tmp_path):
    path = tmp_path / "policy.yaml"
    path.write_text("name: a\nrules: []\n")
    before = load_policy(path).version
    path.write_text("name: a\nrules: []\nmax_input_chars: 10\n")
    assert load_policy(path).version != before


@pytest.mark.parametrize(
    "bad",
    [
        "name: a\nrulez: []\nrules: []",
        "name: a\nrules: [{id: X, check: injecton, action: block}]",
        "name: a\nrules: [{id: X, check: injection, action: mask}]",
    ],
)
def test_mistakes_are_rejected(tmp_path, bad):
    path = tmp_path / "policy.yaml"
    path.write_text(bad)
    with pytest.raises(ValidationError):
        load_policy(path)
