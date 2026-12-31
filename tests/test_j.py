"""Check dotted and dotless j, Dutch IJ and mark attachment in distributed fonts.

Run with make test or python -m pytest tests/test_j.py.
"""

from functools import partial

import pathops
from font_support import binaries, contours, load, named, outlines, positioned, upright, weights


def overlap(a, b):
    return abs(pathops.op(a, b, pathops.PathOp.INTERSECTION).area)


def test_j_family():
    for file in binaries():
        tt, font, _ = load(file)
        shape = partial(named, tt, font)
        draw = partial(upright, tt, font)
        for w in weights(tt, 1):
            font.set_variations({"wght": w})
            context = file, w
            body, dot = contours(draw, "j")
            (bare,) = contours(draw, "ȷ")
            assert list(body) == list(bare) and shape("j")[0][1] == shape("ȷ")[0][1], context
            # Independent rounding of outlines and mark anchors in interpolated fonts.
            for text in ("j̇", "ȷ̇"):
                stem, mark = contours(draw, text)
                assert list(stem) == list(body), context
                assert (
                    max(abs(a - b) for a, b in zip(dot.bounds, mark.bounds, strict=True)) <= 2.1
                ), context
            for text in ("ĳ", "ĵ", "ǰ"):
                stem = contours(draw, text)[0]
                dx = stem.bounds[2] - body.bounds[2]
                for (x, y), (u, v) in zip(body.points, stem.points, strict=True):
                    assert abs(x + dx - u) <= 2 and abs(y - v) <= 1, (context, text)
            for letter in "jȷĵǰ":
                base, hook = outlines(font, positioned(font, letter + "̨"))
                assert overlap(base, hook) > 1, (context, letter)
            for source, expected in (("ĳ́", "íj́"), ("Ĳ́", "ÍJ́")):
                assert shape(source, "nl") == shape(expected, "nl"), (
                    context,
                    source,
                    shape(source),
                )
            accents = [c.bounds for c in contours(draw, "íj́") if c.bounds[1] > 500]
            first, second = accents
            assert abs((first[2] - first[0]) - (second[2] - second[0])) <= 2.1, context
            assert first[2] < second[0] and first[1] == second[1], context
            if w % 25:
                continue
            for mark in "̀́̃̄̆̇̈̉̊̋":
                assert shape("j" + mark) == shape("ȷ" + mark), (context, mark)
                for letter in "jȷ":
                    base, horn, accent = outlines(font, positioned(font, letter + "̛" + mark))
                    assert overlap(base, horn) > 1 and overlap(horn, accent) < 0.01, (
                        context,
                        letter,
                        mark,
                    )
            for letter in "jȷ":
                for mark in "̨̣̱":
                    assert shape(letter + mark)[-1] in shape(letter + "̛" + mark), (
                        context,
                        letter,
                        mark,
                    )
