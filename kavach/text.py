import re
import unicodedata

_LOOKALIKES = str.maketrans("аеорсухіјѕԁοαερτνκ", "aeopcyxijsdoaeptvk")
_SPACED_LETTERS = re.compile(r"(?<!\w)(?:[^\W\d_][ .\-_*]){3,}[^\W\d_](?!\w)")
_NUKTA, _CHANDRABINDU, _ANUSVARA = "\u093c", "\u0901", "\u0902"


def normalise(text: str) -> str:
    """Return lower-case words, one space apart, with obfuscation and spelling variants undone."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    if re.search("[a-z]", text):
        text = text.translate(_LOOKALIKES)
    text = _SPACED_LETTERS.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group()), text)
    text = unicodedata.normalize("NFD", text)
    text = text.replace(_NUKTA, "").replace(_CHANDRABINDU, _ANUSVARA)
    text = re.sub(r"[\u0300-\u036f'’]", "", text)
    return " ".join(re.findall(r"[a-z0-9]+|[\u0900-\u0963\u0966-\u097f]+", text))
