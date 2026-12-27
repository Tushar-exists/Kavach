from functools import cache
from pathlib import Path

import yaml

from .detect import Finding, detect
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
    # Slow to load, so only what needs the model waits for it.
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


@cache
def _model():
    # Trained at start-up in a few seconds, so there is no pickle file to trust.
    return build().fit(*load_examples())


def classify(text: str) -> tuple[str, float]:
    """Return the likeliest attack type and the probability that the text is an attack."""
    model = _model()
    scores = dict(zip(model.classes_, model.predict_proba([text])[0], strict=True))
    attack = 1 - scores.pop("benign")
    return str(max(scores, key=scores.get)), float(attack)


def screen(text: str, threshold: float) -> list[Finding]:
    """Rules first, because they can name the words that fired. The model catches the rest."""
    if findings := detect(text):
        return findings
    check, probability = classify(text)
    return [Finding(check, (f"model {probability:.0%}",))] if probability >= threshold else []
