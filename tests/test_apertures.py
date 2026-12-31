"""Protect extended Latin and currency counters and stem lengths.

Part of the font QA suite. Run python -m pytest tests/test_apertures.py.
"""

from pathlib import Path

import pathops
from font_support import binaries, load, outlines, positioned, weights
from fontTools.ttLib import TTFont


def test_apertures():
    # Number of closed contours after combining overlaps, including inner counters.
    expected = {
        "ĸ": 1,
        "Æ": 2,
        "æ": 3,
        "Œ": 2,
        "œ": 3,
        "Þ": 2,
        "þ": 2,
        "ð": 2,
        "Ŋ": 1,
        "ŋ": 1,
        "Ĳ": 2,
        "ĳ": 4,
        "Ɛ": 1,
        "ɛ": 1,
        "Ɓ": 3,
        "ɓ": 2,
        "Ɗ": 2,
        "ɗ": 2,
        "Ƙ": 1,
        "ƙ": 1,
        "Ƴ": 1,
        "ƴ": 1,
        "₿": 3,
        "₹": 1,
        "₩": 4,
        "₦": 5,
        "₺": 1,
    }
    failures = []
    count = 0
    for src in sorted(Path("fonts").glob("*/*.ttf")):
        f = TTFont(src)
        cmap = f.getBestCmap()
        for w in weights(f, 5):
            gs = f.getGlyphSet(location={"wght": w})
            for ch, n in expected.items():
                path = pathops.Path()
                gs[cmap[ord(ch)]].draw(path.getPen())
                path.simplify(clockwise=True)
                bounds = path.bounds
                if ch == "ĸ":
                    assert 497 <= bounds[3] <= 499
                if ch == "Þ":
                    assert bounds[1] == 0 and bounds[3] == 672
                if ch in "Ŋŋþ":
                    assert bounds[1] <= -200
                if len(path) != n:
                    failures.append((src.stem, w, ch, len(path), n))
                count += 1
    assert count > 0
    assert not failures, (len(failures), failures[:10])
    print(count, "outline checks OK")


def test_hryvnia_open_terminal():
    # The 1.118 variable outline closed between 693 and 694, between named weights.
    for file in binaries():
        t, font, _ = load(file)
        for w in weights(t, 1):
            font.set_variations({"wght": w})
            ink = next(outlines(font, positioned(font, "₴")))
            ink.simplify(clockwise=True)
            assert len(ink) == 1, (file, w)
