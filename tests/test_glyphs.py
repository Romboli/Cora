"""Protect collision-prone sequences, punctuation, currency and stem geometry.

Part of the font QA suite. Run python -m pytest tests/test_glyphs.py.
"""

from functools import partial
from pathlib import Path

import pathops
import uharfbuzz as hb
from font_support import center, upright
from font_support import contours as sorted_contours
from fontTools.ttLib import TTFont

texts = [
    "ÎÎ",
    "ÏÏ",
    "îî",
    "ïï",
    "ŀl",
    "íí",
    "ĳí",
    "ĩĩ",
    "ÆÆ",
    "fî",
    "fï",
    "ŕl",
    "řl",
    "ĺl",
    "ľl",
    "ĽĽ",
    "ĹĹ",
    "fĭ",
    "fī",
    "ĮĮ",
    "Įj",
    "fį",
    "fı",
    "fĵ",
    "ĺi",
    "ľi",
    "rv",
    "rw",
    "rx",
    "ſt",
    "ſf",
    "ﬁlha",
    "aﬃliate",
    "oﬀline",
    "⁷⁹",
    "₇₉",
    "79/80",
    "⅒⅒",
    "ȷȷ",
    "jȷ",
    "ĳĳ",
    "ĳj",
    "ǵǵ",
    "ŕŕ",
    "¶¶",
    "ďi",
    "Aŕ",
    "rj",
    "AƁ",
    "AƊ",
    "ɗl",
    "Ƙl",
    "Ƴl",
    "ƴl",
    "‰‰",
    "µm",
    "°º",
    "ǣǣ",
    "ĳĳí",
    "l·l",
    "L·L",
    "þþ",
    "Ǥǥ",
    "ђђ",
    "Ąĵ",
    "Ęǰ",
    "ƠÝ",
    "ỢṼ",
    "i̱j",
    "í̱j",
    "ĿL",
    "ǥj",
    "ǤG",
    "Ɣɣ",
    "⁵⁴",
    "₄₃",
    "⁷⁴",
    "⁷⁷",
    "²²",
    "₂₂",
    "∕A",
    "✓T",
]


def overlap(shape, text):
    qs = [q for _, q in shape(text, frac=True)]
    return sum(
        abs(pathops.op(q, r, pathops.PathOp.INTERSECTION).area)
        for i, q in enumerate(qs)
        for r in qs[:i]
    )


def gaps(q):
    b = pathops.Path()
    b.moveTo(300, 0)
    b.lineTo(300, 750)
    b.lineTo(301, 750)
    b.lineTo(301, 0)
    b.close()
    bands = sorted(
        (r.bounds[1], r.bounds[3]) for r in pathops.op(q, b, pathops.PathOp.INTERSECTION).contours
    )
    return [c - b for (_, b), (c, _) in zip(bands, bands[1:])]


def test_glyph_geometry():
    for file in Path("fonts/variable").glob("*.ttf"):
        tt = TTFont(file)
        font = hb.Font(hb.Face(file.read_bytes()))

        def shape(text, **features):
            return upright(
                tt, font, text, lang="ca" if text in ("l·l", "L·L") else None, **features
            )

        contours = partial(sorted_contours, shape)
        prev = 0
        for w in range(300, 801, 5):
            font.set_variations({"wght": w})
            for text in texts:
                assert overlap(shape, text) < 1, (file, w, text, overlap(shape, text))
            # Compare the two outside stem sections after removing the italic shear.
            stem = shape("þ")[0][1]
            pts = [(x, y) for _, points in stem for x, y in points]
            right = max(x for x, y in pts if y < -200)
            edges = [
                min((x for x, y in pts if bottom < y < top), key=lambda x: abs(x - right))
                for bottom, top in [(-220, -200), (30, 55), (443, 468), (700, 710)]
            ]
            assert max(edges) - min(edges) < 3, (file, w, edges)
            money = gaps(shape("₽")[0][1])
            peso = gaps(shape("₱")[0][1])
            assert len(money) == 2 and min(money) >= 50, (file, w, money)
            assert len(peso) == 3 and min(peso) >= 32, (file, w, peso)
            d = contours("i")[-1]
            side = d.bounds[3] - d.bounds[1]
            assert side >= prev and side >= 97, (file, w, side, prev)
            prev = side
            for c in "jĳ":
                dots = [p for p in contours(c) if p.bounds[1] > 550]
                assert len(dots) == (2 if c == "ĳ" else 1)
                for dot in dots:
                    assert abs(dot.bounds[3] - dot.bounds[1] - side) <= 2, (file, w, c)
            for a, b in [(":", ";"), ("‘", "’"), ("“", "”")]:
                assert abs(contours(a)[-1].bounds[3] - contours(b)[-1].bounds[3]) < 2
            dot = contours(".")[0]
            height = dot.bounds[3] - dot.bounds[1]
            for c in "…:;!?":
                marks = contours(c)
                if c == ";":
                    marks = marks[-1:]
                if c in "!?":
                    marks = marks[:1]
                for mark in marks:
                    assert abs(mark.bounds[3] - mark.bounds[1] - height) <= 2, (file, w, c)
            x0, y0, x1, y1 = contours("•")[0].bounds
            assert abs((x1 - x0) - (y1 - y0)) <= 3, (file, w, x1 - x0, y1 - y0)
            for c in "⁼₌":
                low, high = contours(c)
                assert high.bounds[1] - low.bounds[3] > 15, (file, w, c)
            for c in "áàéè":
                mark = contours(c)[-1]
                x = shape(c)[0][1].bounds
                assert abs(center(mark) - (x[0] + x[2]) / 2) < 25, (file, w, c)
        print(file, len(texts) * 101, "pair tests")
