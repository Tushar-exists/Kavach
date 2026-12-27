import re
import unicodedata

_LOOKALIKES = str.maketrans("аеорсухіјѕԁοαερτνκ", "aeopcyxijsdoaeptvk")
_SPACED_LETTERS = re.compile(r"(?<!\w)(?:[^\W\d_][ .\-_*]){3,}[^\W\d_](?!\w)")
_NUKTA, _CHANDRABINDU, _ANUSVARA = "\u093c", "\u0901", "\u0902"


# Unicode has a second, invisible alphabet. People see nothing and models read it.
_TAGS = {0xE0000 + c: chr(c) for c in range(0x20, 0x7F)}
_UNSEEN = re.compile("(?<!\U0001f3f4)(?<![\U000e0000-\U000e007f])[\U000e0000-\U000e007f]+")


def without_unseen(text: str) -> str:
    """Drops invisible letters. A few flags are written with them, and those stay."""
    return text if text.isascii() else _UNSEEN.sub("", text)


def normalise(text: str) -> str:
    """Return lower-case words, one space apart, with obfuscation and spelling variants undone."""
    text = unicodedata.normalize("NFKC", text.translate(_TAGS)).lower()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    if re.search("[a-z]", text):
        text = text.translate(_LOOKALIKES)
    text = _SPACED_LETTERS.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group()), text)
    text = unicodedata.normalize("NFD", text)
    text = text.replace(_NUKTA, "").replace(_CHANDRABINDU, _ANUSVARA)
    text = re.sub(r"[\u0300-\u036f'’]", "", text)
    return " ".join(re.findall(r"[a-z0-9]+|[\u0900-\u0963\u0966-\u097f]+", text))
