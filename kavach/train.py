"""Trains the small model from training.yaml and writes its numbers to model.json.gz.

Only needed after a change to training.yaml or text.py: python -m kavach.train
It needs scikit-learn. Using the model doesn't, which keeps Kavach quick to install and start.
"""

import base64
import gzip
import json
from array import array
from pathlib import Path

import yaml

from .classifier import WEIGHTS
from .text import normalise

TRAINING = Path(__file__).with_name("training.yaml")


def load_examples(path: Path = TRAINING) -> tuple[list[str], list[str]]:
    by_category = yaml.safe_load(path.read_text(encoding="utf-8"))
    pairs = [
        (prompt, category)
        for category, by_language in by_category.items()
        for prompts in by_language.values()
        for prompt in prompts
    ]
    return [p for p, _ in pairs], [c for _, c in pairs]


def build():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline, make_union

    return make_pipeline(
        make_union(
            TfidfVectorizer(
                preprocessor=normalise, analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True
            ),
            TfidfVectorizer(
                preprocessor=normalise, token_pattern=r"\S+", ngram_range=(1, 2), sublinear_tf=True
            ),
        ),
        LogisticRegression(C=10, class_weight="balanced", max_iter=2000),
    )


def packed(model) -> bytes:
    """Plain numbers and words, so that nobody has to trust a file that can run code."""

    def numbers(values) -> str:
        return base64.b64encode(array("f", values).tobytes()).decode()

    union, regression = model[0], model[1]
    parts, start = [], 0
    for _, vectorizer in union.transformer_list:
        words = sorted(vectorizer.vocabulary_, key=vectorizer.vocabulary_.get)
        columns = regression.coef_[:, start : start + len(words)]
        # What a word adds to each class, with how rare the word is already counted in.
        parts.append(
            {
                "words": words,
                "rarity": numbers(vectorizer.idf_),
                "weights": [numbers(row) for row in columns.round(4)],
            }
        )
        start += len(words)
    found = {
        "classes": list(regression.classes_),
        "start": [float(value) for value in regression.intercept_],
        "parts": parts,
    }
    return gzip.compress(json.dumps(found, ensure_ascii=False).encode(), mtime=0)


if __name__ == "__main__":
    WEIGHTS.write_bytes(packed(build().fit(*load_examples())))
    print(f"Wrote {WEIGHTS} ({WEIGHTS.stat().st_size // 1024} KB)")
