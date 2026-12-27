"""Reads the words in a PDF, so that a planted order or a card number in one is seen.

It reads ordinary PDFs, in which text is stored as text. A scan is a picture of text, and an
encrypted or unusual file may give nothing. Then `words` returns "", and the log says that the file
wasn't checked.
"""

import re
import zlib
from collections.abc import Iterator

_MOST = 8_000_000  # bytes in all, once unpacked: a small file can grow without end
_OBJECT = re.compile(rb"(?<!\d)(\d{1,10})\s{1,9}\d{1,5}\s{1,9}obj\b")
_MOST_DRAWN = 3_000_000
_NO_WORDS = re.compile(
    rb"/Length1\b|/Length2\b|/Subtype\s*/(?:Image|Type1C|CIDFontType0C|OpenType|XML)\b"
)
_FONTS = re.compile(rb"/([\w.+-]+)\s+(\d+)\s+\d+\s+R\b")
_MAPPED = re.compile(rb"/ToUnicode\s+(\d+)\s+\d+\s+R\b")
_HEX = re.compile(rb"<([0-9A-Fa-f\s]*)>")
_TOKEN = re.compile(
    rb"/([\w.+-]+)\s+[\d.+-]+\s+Tf\b"  # a font
    rb"|(\()"  # (text), which _tokens reads to its end
    rb"|<([0-9A-Fa-f\s]*)>"  # <hex text>
    rb"|(\[)|(\])"
    rb"|([+-]?\d*\.?\d+)(?=[\s\]()<+-])"
    rb"|(T\*|Td|TD|Tm|Tj|TJ|'|\"|ET)(?![\w*])",
    re.S,
)
_MARK = re.compile(rb"\\.|[()]", re.S)
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


def _objects(data: bytes) -> dict[int, tuple[bytes, bytes]]:
    """Every object: its description and, if it has one, its unpacked stream."""
    left, found = _MOST, {}
    for piece in data.split(b"endobj"):
        start = _OBJECT.search(piece)
        if not start:
            continue
        number, head, stream = start[1], piece[start.end() :], b""
        at = head.find(b"stream")
        if at >= 0:
            end = head.rfind(b"endstream")
            head, stream = head[:at], head[at + 6 : end if end > at else None]
            stream = stream.removeprefix(b"\r").removeprefix(b"\n")
            if _NO_WORDS.search(head):
                stream = b""
            elif b"FlateDecode" in head:
                try:
                    stream = zlib.decompressobj().decompress(stream, left)
                except zlib.error:
                    stream = b""
            elif b"/Filter" in head:
                stream = b""  # a picture, or something else that isn't text
            left -= len(stream)
            if left <= 0:
                raise ValueError("too much to read")
        found[int(number)] = head, stream
        if b"/ObjStm" in head:
            first = re.search(rb"/First\s+(\d+)", head)
            at = int(first[1]) if first else 0
            pairs = re.findall(rb"(\d+)\s+(\d+)", stream[:at])
            for (inner, start), after in zip(pairs, [*pairs[1:], (b"", None)], strict=True):
                end = at + int(after[1]) if after[1] is not None else len(stream)
                found.setdefault(int(inner), (stream[at + int(start) : end], b""))
    return found


def _letters(table: bytes) -> dict[int, str]:
    """What a font's codes stand for."""

    def text(code: bytes) -> str:
        digits = re.sub(rb"\s", b"", code).decode()
        if len(digits) % 2:  # some programs write a rare letter's number as it is
            return chr(int(digits, 16)) if int(digits, 16) < 0x110000 else ""
        return bytes.fromhex(digits).decode("utf-16-be", "ignore")

    found: dict[int, str] = {}
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", table, re.S):
        codes = _HEX.findall(block)
        for code, letter in zip(codes[::2], codes[1::2], strict=False):
            found[int(code, 16)] = text(letter)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", table, re.S):
        lines = re.findall(rb"<(\w+)>\s*<(\w+)>\s*(?:<(\w+)>|\[(.*?)\])", block, re.S)
        for low, high, start, listed in lines:
            first, last = int(low, 16), min(int(high, 16), int(low, 16) + 65_535)
            if listed:
                for n, letter in enumerate(_HEX.findall(listed)[: last - first + 1]):
                    found[first + n] = text(letter)
            elif letters := text(start):
                for n in range(last - first + 1):
                    if (code := ord(letters[-1]) + n) < 0x110000:
                        found[first + n] = letters[:-1] + chr(code)
    return found


def _plain(raw: bytes) -> bytes:
    def change(hit: re.Match) -> bytes:
        what = hit[1]
        if what[:1].isdigit():
            return bytes([int(what, 8) & 255])
        return b"" if what in (b"\n", b"\r\n") else _ESCAPES.get(what, what)

    return re.sub(rb"\\([0-7]{1,3}|\r\n|.)", change, raw, flags=re.S)


def _decode(raw: bytes, letters: dict[int, str]) -> str:
    if not letters:
        return raw.decode("cp1252", "ignore")
    wide = max(letters) > 255 or (len(raw) % 2 == 0 and raw[:1] == b"\0")
    codes = [raw[n] << 8 | raw[n + 1] for n in range(0, len(raw) - 1, 2)] if wide else raw
    return "".join(letters.get(code, "") for code in codes)


def _tokens(stream: bytes) -> Iterator[tuple[bytes, ...]]:
    at = 0
    while hit := _TOKEN.search(stream, at):
        at, groups = hit.end(), hit.groups(b"")
        if groups[1]:
            start, depth = at, 1
            while depth and (mark := _MARK.search(stream, at)):
                at = mark.end()
                depth += {b"(": 1, b")": -1}.get(mark[0], 0)
            if depth:
                return  # it never ends, so the rest isn't text
            yield groups[0], stream[start : at - 1] or b" ", *groups[2:]
        else:
            yield groups


def _page(stream: bytes, fonts: dict[bytes, dict[int, str]]) -> str:
    out, letters, numbers, listed = [], {}, [], False
    for font, text, code, opens, closes, number, does in _tokens(stream):
        if font:
            letters = fonts.get(font, {})
        elif text:
            out.append(_decode(_plain(text), letters))
        elif code:
            clean = re.sub(rb"\s", b"", code)
            out.append(_decode(bytes.fromhex((clean + b"0" * (len(clean) % 2)).decode()), letters))
        elif opens or closes:
            listed = bool(opens)
        elif number:
            # Inside a list, a wide step back is the space between two words.
            if listed and float(number) < -180:
                out.append(" ")
            numbers = [*numbers[-5:], float(number)]
        elif does in (b"Td", b"TD") and len(numbers) >= 2 and not numbers[-1]:
            out.append(" ")
        elif does not in (b"Tj", b"TJ"):
            out.append("\n")
    return "".join(out)


def words(data: bytes) -> str:
    if b"/Encrypt" in data:
        return ""
    try:
        objects = _objects(data)
        fonts: dict[bytes, dict[int, str]] = {}
        for head, _ in objects.values():
            for name, number in _FONTS.findall(head):
                font = objects.get(int(number), (b"", b""))[0]
                if b"/Font" in font and (table := _MAPPED.search(font)):
                    fonts.setdefault(name, _letters(objects.get(int(table[1]), (b"", b""))[1]))
        drawn = [s for _, s in objects.values() if b"BT" in s and b"ET" in s]
        if sum(map(len, drawn)) > _MOST_DRAWN:
            return ""
        pages = [_page(s, fonts) for s in drawn]
    except (ValueError, OverflowError, RecursionError):
        return ""
    text = re.sub(r"[ \t\xa0]+", " ", "\n".join(pages))
    return re.sub(r" ?\n[ \n]*\n", "\n\n", text).strip()
