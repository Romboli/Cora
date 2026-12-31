"""Check dot placement, ligature marks, symbol ink growth and fractional amounts.

Part of the font QA suite. Run python -m pytest tests/test_editorial.py.
"""

from functools import partial
from io import BytesIO

import freetype as ft
import pathops
from font_support import binaries, center, load, upright, weights
from font_support import contours as sorted_contours


def test_editorial():
    def verify():
        a, b = contours("i")
        u, v = contours("i̇")
        assert max(abs(j - k) for j, k in zip(b.bounds, v.bounds)) <= 2, (
            file,
            w,
            b.bounds,
            v.bounds,
        )
        assert len(contours("i̇́")) == 3
        for text in ["ị", "ị́", "ị̃"]:
            dot, stem = contours(text)[:2]
            assert abs(center(dot) - center(stem)) < 2, (file, w, text)
        for text in ["j̧", "ȷ̧"]:
            (_, base), (_, mark) = shape(text)
            assert mark.bounds[1] >= -369
            assert abs(pathops.op(base, mark, pathops.PathOp.INTERSECTION).area) > 20
        for text in ["ﬁ́", "ﬃ́", "ﬁ̀", "ﬃ̃"]:
            (_, base), (_, mark) = shape(text)
            stem = max(base.contours, key=lambda c: center(c))
            assert abs(center(mark) - center(stem)) < 12 and mark.bounds[3] <= 700, (
                file,
                w,
                text,
                mark.bounds,
            )
            assert not pathops.op(base, mark, pathops.PathOp.INTERSECTION).area
        colon = contours(":")[-1]
        semi = contours(";")[-1]
        assert max(abs(colon.bounds[k] - semi.bounds[k]) for k in (1, 3)) < 2
        for text, n in [
            ("1/2 345/678", 2),
            ("123/456 789/012", 2),
            ("1/2 100%", 1),
            ("1/2 345", 0),
            ("1 234/5", 0),
        ]:
            for prop in (0, 1):
                assert (
                    sum(k == "fraction.compact" for k, _ in shape(text, frac=1, pnum=prop)) == n
                ), (text, file, w)

    count = 0
    for file in binaries():
        tt, font, raw = load(file)
        slant = tt["post"].italicAngle
        shape = partial(upright, tt, font)
        contours = partial(sorted_contours, shape)
        ink = {}
        for w in weights(tt, 5):
            font.set_variations({"wght": w})
            verify()
            count += 1
            if "fvar" in tt:
                ink[w] = {c: abs(shape(c)[0][1].area) for c in "«»‹›-‐‑–—−§√∞✓Ω"}
        if ink:
            for c in ink[300]:
                assert ink[800][c] > ink[300][c] * 1.20, (c, ink[800][c] / ink[300][c])
            continue
        face = ft.Face(BytesIO(raw))
        if w == 800:
            for size in [13, 14] if slant else [13]:
                face.set_pixel_sizes(0, size)
                face.load_char("e", ft.FT_LOAD_RENDER)
                b = face.glyph.bitmap
                assert (
                    min(b.buffer[i * b.width + b.width // 2] for i in range(1, b.rows // 2)) < 128
                ), (file, size)
        if w == 300 and not slant:
            face.set_pixel_sizes(0, 11)
            for c in "iı":
                face.load_char(c, ft.FT_LOAD_RENDER)
                b = face.glyph.bitmap
                assert max(b.buffer[: b.width]) >= 128 and max(b.buffer[-b.width :]) >= 128, (
                    file,
                    c,
                )
    assert count > 0
    print(count, "editorial, raster and contextual settings passed")
