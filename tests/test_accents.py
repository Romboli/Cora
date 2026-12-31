"""Verify stacked accent clearance and connected ogoneks.

Part of the font QA suite. Run python -m pytest tests/test_accents.py.
"""

import unicodedata as ud
from collections import Counter
from pathlib import Path

import uharfbuzz as hb
import pathops
import pytest
from font_support import binaries, load, outlines, positioned, weights
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont


def test_mark_clearance():
    gaps: Counter[float] = Counter()
    for p in [*Path("fonts/variable").glob("*.ttf"), *Path("fonts/ttf").glob("*.ttf")]:
        tt = TTFont(p)
        font = hb.Font(hb.Face(p.read_bytes()))
        cases = []
        for cp, name in tt.getBestCmap().items():
            c = chr(cp)
            s = ud.normalize("NFD", c)
            top = [m for m in s[1:] if ud.combining(m) == 230]
            if not top or c in "Ľľďť":
                continue
            base = {"i": "ı", "j": "ȷ"}.get(s[0], s[0])
            if ord(base) not in tt.getBestCmap():
                continue
            cases.append(
                (c, font.get_nominal_glyph(cp), font.get_nominal_glyph(ord(base)), len(top))
            )
        for w in weights(tt):
            font.set_variations({"wght": w})
            for c, gid, base, n in cases:
                pen = RecordingPen()
                font.draw_glyph_with_pen(gid, pen)
                ceiling = font.get_glyph_extents(base).y_bearing
                bands = []
                for op, pts in pen.value:
                    if op == "moveTo":
                        bounds = BoundsPen(None)
                    getattr(bounds, op)(*pts)
                    if op == "closePath" and bounds.bounds[1] > ceiling:
                        bands.append((bounds.bounds[1], bounds.bounds[3]))
                levels = 0
                for low, high in sorted(bands):
                    if low > ceiling:
                        levels += 1
                        gap = round(low - ceiling)
                        gaps[gap] += 1
                        assert 20 <= gap <= 62, (p, w, c, gap)
                    ceiling = max(high, ceiling)
                assert levels == n, (p, w, c, n, bands)
    print(len(cases), "forms per setting", sum(gaps.values()), "accent gaps", min(gaps), max(gaps))


def test_ogonek_join():
    for path in binaries():
        tt, font, _ = load(path)

        def ink(char):
            shape = next(outlines(font, positioned(font, char)))
            # Variable masters can have overlapping contours before rasterization.
            return pathops.simplify(shape)

        for w in weights(tt):
            font.set_variations({"wght": w})
            for c, base in zip("ĄąĘęĮįŲųǪǫǬǭ", "AaEeIiUuOoŌō", strict=True):
                check_hook(ink(c), ink(base), (path, w, c))


def check_hook(joined, plain, context):
    # The hook must extend below the base and share a contour with it.
    floor = plain.bounds[1]
    assert len(joined) == len(plain), context
    assert any(q.bounds[1] < floor - 50 and q.bounds[3] > floor + 50 for q in joined.contours), (
        context
    )


def test_missing_ogonek():
    path = next(Path("fonts/ttf").glob("*-Regular.ttf"))
    _, font, _ = load(path)
    base = next(outlines(font, positioned(font, "A")))
    with pytest.raises(AssertionError, match="Ą"):
        check_hook(base, base, (path, 400, "Ą"))
