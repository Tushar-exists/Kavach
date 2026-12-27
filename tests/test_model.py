import subprocess
import sys

import pytest

from kavach.classifier import _chances


def test_the_numbers_in_the_file_are_those_of_the_training():
    """Whoever changes training.yaml or text.py has to run: python -m kavach.train"""
    pytest.importorskip("sklearn")
    from kavach.train import build, load_examples

    texts, answers = load_examples()
    model = build().fit(texts, answers)
    some = [*texts[::25], "", "a", "ab cd", "🙂", "a a a a a", "x" * 3000]
    for text, chances in zip(some, model.predict_proba(some), strict=True):
        assert list(_chances(text).values()) == pytest.approx(list(chances), abs=0.01), text[:60]


def test_kavach_runs_without_the_training_library():
    code = "import sys, kavach.server, kavach.classifier as c; c.classify('hi'); "
    code += "sys.exit('sklearn' in sys.modules or 'numpy' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
