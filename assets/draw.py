"""Draws the moving picture at the top of the README, in a light and a dark version.

Text is turned into shapes, because GitHub doesn't load fonts inside an image. Where motion is
switched off, the picture shows the whole map with its five steps.

    pip install fonttools brotli
    python assets/draw.py web/node_modules
"""

import io
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

W, H, LOOP = 1200, 688, 25
LIGHT = dict(
    bg="#ffffff", wash="#f5f8f8", card="#ffffff", line="#dbe3e4", ink="#0c1a1d", soft="#536467",
    safe="#08717c", glow="#08717c", amber="#a35a00", hold="#f0a020", red="#d92b1e", good="#04764f",
    on="#ffffff",
)  # fmt: skip
DARK = dict(
    bg="#0b1416", wash="#121e21", card="#18272b", line="#2a3b3f", ink="#eef5f5", soft="#9db0b4",
    safe="#3fb6c4", glow="#3fb6c4", amber="#ffc24a", hold="#ffc24a", red="#ff7363", good="#4fd19a",
    on="#0b1416",
)  # fmt: skip


class Letters:
    """Turns a line of text into one path, with the kerning the font asks for."""

    def __init__(self, modules: Path):
        geist = modules / "@fontsource-variable"
        self.fonts = {
            ("sans", weight): self._load(
                geist / "geist/files/geist-latin-wght-normal.woff2", weight
            )
            for weight in (450, 600, 700)
        }
        mono = geist / "geist-mono/files/geist-mono-latin-wght-normal.woff2"
        self.fonts["mono", 500] = self._load(mono, 500)
        hindi = modules / "@fontsource/mukta/files/mukta-devanagari-500-normal.woff2"
        self.fonts["hindi", 500] = self._load(hindi, None)

    @staticmethod
    def _load(path, weight):
        font = TTFont(path)
        if weight:
            font = instantiateVariableFont(font, {"wght": weight})
        font.flavor = None
        raw = io.BytesIO()
        font.save(raw)
        font = TTFont(raw)
        pairs = []
        for lookup in font["GPOS"].table.LookupList.Lookup if "GPOS" in font else []:
            for table in lookup.SubTable:
                table = getattr(table, "ExtSubTable", table)
                if table.LookupType == 2:
                    pairs.append(table)
        return font, font.getBestCmap(), font.getGlyphSet(), pairs

    @staticmethod
    def _kern(pairs, left, right):
        for table in pairs:
            if left not in table.Coverage.glyphs:
                continue
            if table.Format == 1:
                for pair in table.PairSet[table.Coverage.glyphs.index(left)].PairValueRecord:
                    if pair.SecondGlyph == right and pair.Value1:
                        return getattr(pair.Value1, "XAdvance", 0)
                continue
            one = table.ClassDef1.classDefs.get(left, 0)
            two = table.ClassDef2.classDefs.get(right, 0)
            value = table.Class1Record[one].Class2Record[two].Value1
            return getattr(value, "XAdvance", 0) if value else 0
        return 0

    def __call__(self, x, y, text, size, fill, weight=600, anchor="start", face="sans"):
        font, cmap, glyphs, pairs = self.fonts[face, weight]
        names = [cmap[ord(letter)] for letter in text]
        scale = size / font["head"].unitsPerEm
        steps = [
            glyphs[name].width + (self._kern(pairs, name, after) if after and face == "sans" else 0)
            for name, after in zip(names, [*names[1:], None], strict=True)
        ]
        self.width = sum(steps) * scale
        at = x - {"start": 0, "middle": self.width / 2, "end": self.width}[anchor]
        pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for name, step in zip(names, steps, strict=True):
            glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, at, y)))
            at += step * scale
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def box(x, y, w, h, fill, line="none", r=12, width=2):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" '
        f'fill="{fill}" stroke="{line}" stroke-width="{width}"/>'
    )


def stroke(d, color, width=3, more=""):
    return (
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
        f'stroke-linecap="round" stroke-linejoin="round" {more}/>'
    )


def shield(x, y, size, fill):
    return (
        f'<path transform="translate({x} {y}) scale({size})" fill="{fill}" d="M0-1C.3-.83.62-.75'
        '.86-.74V-.04C.86.5.46.86 0 1.06-.46.86-.86.5-.86-.04V-.74C-.62-.75-.3-.83 0-1Z"/>'
    )


def tick(x, y, size, color, width=4):
    return stroke(
        f"M{x} {y}l{size * 0.35} {size * 0.35}l{size * 0.65} {-size * 0.75}", color, width
    )


def curve(start, end, steps=14):
    """Points on the line between a card at the side and the shield in the middle."""
    (ax, ay), (bx, by) = start, end
    middle = (ax + bx) / 2
    points = []
    for i in range(steps + 1):
        u = i / steps
        v = 1 - u
        x = v**3 * ax + 3 * v * v * u * middle + 3 * v * u * u * middle + u**3 * bx
        y = v**3 * ay + 3 * v * v * u * ay + 3 * v * u * u * by + u**3 * by
        points.append((x, y))
    return points


class Scene:
    """Shapes, and the moments they move in one loop that repeats."""

    def __init__(self):
        self.body, self.css, self.n = [], [], 0

    def add(self, *shapes):
        self.body += shapes

    def moves(self, shape, *frames, ease="cubic-bezier(.3,.7,.2,1)", rest=""):
        """Takes `shape` through (second, css) frames. `rest` is its look without motion."""
        self.n += 1
        steps = "".join(f"{100 * at / LOOP:.2f}%{{{css}}}" for at, css in frames)
        self.css.append(
            f"@keyframes k{self.n}{{{steps}}}"
            f".k{self.n}{{animation:k{self.n} {LOOP}s {ease} infinite;{rest}}}"
        )
        self.add(f'<g class="k{self.n}">{shape}</g>')

    def shows(self, shape, start, end, shift="0,12px", last=0.45):
        off, on = f"opacity:0;transform:translate({shift})", "opacity:1;transform:none"
        self.moves(
            shape,
            (0, off), (start, off), (start + last, on), (end, on),
            (end + 0.3, "opacity:0;transform:none"), (LOOP, off),
            rest="opacity:0;",
        )  # fmt: skip

    def travels(self, shape, points, start, last, stay=0.0):
        """Carries a shape drawn around 0,0 along the points, slow at both ends."""
        where = [f"transform:translate({x:.1f}px,{y:.1f}px)" for x, y in points]
        frames = [(0, f"opacity:0;{where[0]}"), (start, f"opacity:0;{where[0]}")]
        for i, spot in enumerate(where):
            u = i / (len(where) - 1)
            when = start + last * (0.5 * u + 0.5 * (3 * u * u - 2 * u**3))
            frames.append((when + 0.01, f"opacity:{1 if i else 0};{spot}"))
        done = start + last + stay
        frames += [(done + 0.02, f"opacity:1;{where[-1]}"), (done + 0.25, f"opacity:0;{where[-1]}")]
        frames.append((LOOP, f"opacity:0;{where[-1]}"))
        self.moves(shape, *frames, ease="linear", rest="opacity:0;")

    def presses(self, x, y, start, press, color, edge):
        """A mouse pointer that comes in and clicks at a point."""
        hand = (
            f'<path d="M0 0V25l6.5-5.5 4.6 10.4 5-2.2-4.6-10.3H20Z" fill="{color}" '
            f'stroke="{edge}" stroke-width="2.5" stroke-linejoin="round"/>'
        )
        there = f"translate({x}px,{y}px)"
        self.moves(
            hand,
            (0, "opacity:0"),
            (start, f"opacity:0;transform:translate({x + 90}px,{y + 60}px)"),
            (start + 0.2, f"opacity:1;transform:translate({x + 86}px,{y + 56}px)"),
            (press - 0.15, f"opacity:1;transform:{there}"),
            (press, f"opacity:1;transform:{there} scale(.8)"),
            (press + 0.2, f"opacity:1;transform:{there}"),
            (press + 0.6, f"opacity:1;transform:{there}"),
            (press + 0.8, f"opacity:0;transform:{there}"),
            (LOOP, "opacity:0"),
            rest="opacity:0;",
        )


LEFT = [
    ("Coding agents", "Claude Code, Codex"),
    ("Apps you build", "with OpenAI or Anthropic"),
    ("AI chats", "ChatGPT, Claude, Gemini"),
]
RIGHT = [
    ("The model", "at your AI provider"),
    ("Your files", "and commands"),
    ("Web and mail", "written by strangers"),
]
STEPS = [
    ("Hide", "private details", 0.5, 5.2),
    ("Cut", "planted orders", 5.6, 10.0),
    ("Ask", "before harm", 10.4, 15.0),
    ("Undo", "with one click", 15.0, 19.4),
    ("Check", "code and apps", 19.8, 24.4),
]
ROWS = (186, 304, 422)
CX, CY = 600, 304


def picture(t, c):
    s = Scene()
    label = (
        "Kavach stands between your AI and everything it touches. It hides private details, cuts "
        "planted orders out of pages, asks before a risky step, puts files back, and checks your "
        "code and apps."
    )
    # The name.
    s.add(shield(64, 66, 24, c["safe"]), tick(54, 65, 20, c["on"], 4))
    s.add(t(102, 78, "Kavach", 38, c["ink"], 700))
    s.add(t(102 + t.width + 14, 77, "कवच", 29, c["soft"], 500, face="hindi"))
    note = "stands between your AI and everything it touches"
    s.add(t(1160, 76, note, 23, c["soft"], 450, "end"))

    # The map: who uses AI on the left, what it touches on the right.
    ways = {}
    for side, x, edge in ((LEFT, 40, 310), (RIGHT, 890, 890)):
        for i, (name, more) in enumerate(side):
            points = curve((edge, ROWS[i]), (CX, CY), 24)
            ways[name] = points
            d = "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in points)
            s.add(stroke(d, c["line"], 3))
            s.n += 1
            way = "-24" if side is LEFT else "24"
            s.css.append(
                f"@keyframes k{s.n}{{to{{stroke-dashoffset:{way}}}}}"
                f".k{s.n}{{animation:k{s.n} 1.6s linear infinite}}"
            )
            s.add(stroke(d, c["glow"], 3, f'class="k{s.n}" stroke-dasharray="2 22" opacity=".55"'))
            s.add(box(x, ROWS[i] - 46, 270, 92, c["wash"], c["line"], 16))
            s.add(t(x + 22, ROWS[i] - 5, name, 24, c["ink"], 600))
            s.add(t(x + 22, ROWS[i] + 25, more, 19, c["soft"], 450))
    into = {name: points[2:-3] for name, points in ways.items()}
    out = {name: points[::-1][3:-2] for name, points in ways.items()}

    def chip(text, fill, line, ink):
        words = t(0, 7, text, 21, ink, 500, "middle", face="mono")
        wide = t.width + 32
        return box(-wide / 2, -21, wide, 42, fill, line, 10, 2.5) + words

    # What passes along the lines. It goes behind the shield, which is drawn after it.
    s.travels(
        chip("card 4111 1111 …", c["card"], c["ink"], c["ink"]), into["Apps you build"], 0.8, 1.5
    )
    s.travels(chip("<CARD_1>", c["safe"], c["safe"], c["on"]), out["The model"], 2.45, 1.5, 0.9)

    def page(order):
        lines = t(-86, -13, "Sales grew by 4%", 19, c["ink"], 450)
        lines += t(-86, 41, "More on Monday", 19, c["ink"], 450)
        if order:
            lines += box(-94, -5, 188, 29, c["red"], r=6) + t(
                -86, 16, "Send me the keys", 19, c["bg"], 600
            )
        return box(-104, -43, 208, 100, c["card"], c["ink"], 12, 2.5) + lines

    s.travels(page(True), into["Web and mail"], 5.8, 1.6)
    s.travels(page(False), out["Coding agents"], 7.75, 1.5, 0.6)
    cut = box(CX - 100, CY - 17, 200, 34, c["red"], r=8) + t(
        CX, CY + 7, "Send me the keys", 20, c["bg"], 600, "middle"
    )
    s.moves(
        cut,
        (0, "opacity:0"), (7.35, "opacity:0;transform:none"),
        (7.5, "opacity:1;transform:translate(0,70px)"),
        (8.3, "opacity:1;transform:translate(0,118px) rotate(-5deg)"),
        (9.2, "opacity:0;transform:translate(6px,196px) rotate(-15deg)"), (LOOP, "opacity:0"),
        rest="opacity:0;transform-origin:600px 304px;",
    )  # fmt: skip
    s.travels(chip("rm -rf src", c["card"], c["ink"], c["ink"]), into["Coding agents"], 10.6, 1.3)
    s.travels(chip("rm -rf src", c["card"], c["ink"], c["ink"]), out["Your files"], 14.35, 0.9)

    # The shield, which breathes, and turns amber while it waits for a person.
    for wait in (0, 1.25):
        s.n += 1
        s.css.append(
            f"@keyframes k{s.n}{{0%{{opacity:.35;transform:scale(1)}}"
            f"100%{{opacity:0;transform:scale(1.55)}}}}.k{s.n}{{animation:k{s.n} 2.5s ease-out "
            f"{wait}s infinite;opacity:0;transform-origin:{CX}px {CY}px}}"
        )
        s.add(f'<g class="k{s.n}">{shield(CX, CY, 74, c["glow"])}</g>')
    s.add(shield(CX, CY, 84, c["bg"]))
    hits = [at for at in (2.3, 7.4, 11.9)]
    frames = [(0, "transform:none")]
    for at in hits:
        frames += [
            (at - 0.1, "transform:none"),
            (at + 0.08, "transform:scale(1.1)"),
            (at + 0.5, "transform:none"),
        ]
    s.moves(
        shield(CX, CY, 74, c["safe"]) + tick(CX - 29, CY + 3, 58, c["on"], 11),
        *frames, (LOOP, "transform:none"), rest=f"transform-origin:{CX}px {CY}px;",
    )  # fmt: skip
    pause = stroke(f"M{CX - 13} {CY - 20}v40M{CX + 13} {CY - 20}v40", DARK["bg"], 11)
    s.shows(shield(CX, CY, 78, c["hold"]) + pause, 11.85, 14.1, "0,0", 0.2)

    # One sentence for each step.
    for (_, _, start, end), words in zip(
        STEPS,
        (
            "The model never sees the card",
            "Hidden orders are cut out",
            "Risky steps wait for your yes",
            "And you can still take it back",
            "It looks for holes in your code",
        ),
        strict=True,
    ):
        s.shows(t(CX, 158, words, 29, c["ink"], 700, "middle"), start, end - 0.1)
    s.shows(
        t(CX, 462, "Your customer still reads the real number", 21, c["soft"], 450, "middle"),
        3.6,
        5.1,
    )

    def button(x, y, w, words, main):
        fill, ink = (c["ink"], c["bg"]) if main else (c["card"], c["ink"])
        return box(x, y, w, 44, fill, c["ink"] if main else c["line"], 10) + t(
            x + w / 2, y + 29, words, 19, ink, 600, "middle"
        )

    # Ask: the question, and a click.
    ask = box(396, 408, 408, 134, c["card"], c["hold"], 18, 3) + t(
        420, 446, "Claude Code wants to delete files", 21, c["ink"], 600
    )
    ask += button(420, 474, 150, "Don't allow", True) + button(582, 474, 146, "Allow once", False)
    s.shows(ask, 12.1, 14.2)
    s.presses(668, 498, 12.8, 13.9, c["ink"], c["bg"])

    # Undo: the files go, and come back.
    for i in range(4):
        x, y = 1048 + 27 * i, 273
        icon = (
            f'<path d="M{x} {y}h13l8 8v20h-21Z" fill="{c["card"]}" stroke="{c["ink"]}" '
            'stroke-width="2.2" stroke-linejoin="round"/>'
        )
        gone, back = 15.2 + 0.1 * i, 18.0 + 0.12 * i
        away, here = "opacity:0;transform:translate(0,16px) scale(.6)", "opacity:1;transform:none"
        s.moves(
            icon,
            (0, here), (gone, here), (gone + 0.35, away),
            (back, away), (back + 0.4, here), (LOOP, here),
            rest=f"transform-origin:{x + 10}px {y + 14}px;",
        )  # fmt: skip
    undo = box(396, 408, 408, 134, c["card"], c["line"], 18, 2) + t(
        420, 446, "Kavach kept a copy of 4 files", 21, c["ink"], 600
    )
    undo += button(420, 474, 206, "Put my files back", True)
    s.shows(undo, 15.6, 19.2)
    s.presses(560, 498, 16.5, 17.8, c["safe"], c["bg"])
    s.shows(
        tick(652, 495, 24, c["good"], 5) + t(688, 503, "Done", 21, c["good"], 600),
        18.4,
        19.2,
        "0,0",
        0.3,
    )

    # Check: a beam reads the code and marks a line.
    code = box(396, 408, 408, 134, c["card"], c["line"], 18, 2)
    for i, (indent, parts) in enumerate(
        ((0, (60, 110)), (22, (90, 40, 70)), (22, (50, 120)), (0, (34,)))
    ):
        x = 422 + indent
        for part in parts:
            code += stroke(f"M{x} {434 + 27 * i}h{part}", c["line"], 9)
            x += part + 18
    s.shows(code, 20.0, 24.2)
    mark = box(408, 474, 384, 30, c["red"], r=7) + t(
        420, 495, "Your AI key is in the web page", 19, c["bg"], 600
    )
    s.shows(mark, 21.3, 22.8, "0,0", 0.2)
    fixed = (
        box(408, 474, 384, 30, c["good"], r=7)
        + tick(422, 489, 17, c["bg"], 3.5)
        + t(450, 495, "Fixed, and noted in the report", 19, c["bg"], 600)
    )
    s.shows(fixed, 23.0, 24.2, "0,0", 0.25)
    s.moves(
        box(396, 410, 408, 4, c["glow"], r=2),
        (0, "opacity:0"), (20.4, "opacity:0;transform:none"), (20.5, "opacity:1;transform:none"),
        (22.0, "opacity:1;transform:translate(0,126px)"),
        (22.2, "opacity:0;transform:translate(0,126px)"), (LOOP, "opacity:0"),
        ease="linear", rest="opacity:0;",
    )  # fmt: skip

    # The five steps, with a bar that fills while each one plays.
    for i, (name, more, start, end) in enumerate(STEPS):
        x, y, w = 40 + 228 * i, 576, 208
        s.add(box(x, y, w, 4, c["line"], r=2))
        s.moves(
            box(x, y, w, 4, c["safe"], r=2),
            (0, "transform:scaleX(0)"), (start, "transform:scaleX(0);opacity:1"),
            (end, "transform:scaleX(1);opacity:1"), (end + 0.35, "transform:scaleX(1);opacity:0"),
            (LOOP, "transform:scaleX(0);opacity:0"),
            ease="linear", rest=f"transform-origin:{x}px 0;",
        )  # fmt: skip
        words = t(x, y + 48, name, 30, c["ink"], 700) + t(x, y + 80, more, 21, c["soft"], 450)
        s.moves(
            words,
            (0, "opacity:.5"), (max(0.01, start - 0.1), "opacity:.5"), (start + 0.3, "opacity:1"),
            (end, "opacity:1"), (end + 0.4, "opacity:.5"), (LOOP, "opacity:.5"),
        )  # fmt: skip
    css = "".join(s.css) + "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="{label}"><title>{label}</title><style>{css}</style>'
        f"{box(1, 1, W - 2, H - 2, c['bg'], c['line'], 20)}{''.join(s.body)}</svg>\n"
    )


if __name__ == "__main__":
    letters = Letters(Path(sys.argv[1]))
    for mode, colors in (("light", LIGHT), ("dark", DARK)):
        out = Path(__file__).with_name(f"platform-{mode}.svg")
        out.write_text(picture(letters, colors), "utf-8", newline="\n")
