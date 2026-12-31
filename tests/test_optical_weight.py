"""Check stroke balance in the shipped fonts, including interpolated weights.

Run with make test or python -m pytest tests/test_optical_weight.py.
"""

import pathops
from font_support import binaries, center, load, upright, weights
from fontTools.pens.perimeterPen import PerimeterPen


def vertical_ink(shape, bottom, top):
    """Measure a horizontal stroke through a narrow strip at the optical axis."""
    x = center(shape)
    strip = pathops.Path()
    pen = strip.getPen()
    pen.moveTo((x - 5, bottom))
    pen.lineTo((x - 5, top))
    pen.lineTo((x + 5, top))
    pen.lineTo((x + 5, bottom))
    pen.closePath()
    return abs(pathops.op(shape, strip, pathops.PathOp.INTERSECTION).area) / 10


def stroke_proxy(shape):
    """Twice area over perimeter approximates thickness for long strokes."""
    pen = PerimeterPen(None, tolerance=0.01)
    shape.draw(pen)
    return 2 * abs(shape.area) / pen.value


def test_schwa_strokes():
    for file in binaries():
        tt, font, _ = load(file)
        for w in weights(tt, step=1):
            font.set_variations({"wght": w})
            schwa, e, o = [upright(tt, font, c)[0][1] for c in "ƏEO"]
            # Isolate the bar from the two curves. Allow for diagonal contrast and grid rounding.
            for reference, low, high in [(e, 160, 500), (o, -20, 160), (o, 500, 700)]:
                actual = vertical_ink(schwa, low, high)
                expected = vertical_ink(reference, low, high)
                assert abs(actual - expected) <= 4, (file, w, low, actual, expected)


def test_related_stroke_weights():
    # Open terminals and overlapping stems depress the proxy relative to closed bowls.
    # Use wider envelopes for those shapes, and tight parity for the rotated lowercase e.
    pairs = {
        ("Ə", "O"): (0.90, 1.05),
        ("ə", "e"): (0.99, 1.01),
        ("Ʒ", "S"): (0.90, 1.10),
        ("ʒ", "z"): (0.95, 1.15),
        ("Ђ", "D"): (0.78, 1.05),
        ("Ω", "O"): (0.85, 1.05),
        ("π", "n"): (0.78, 1.05),
        ("∏", "H"): (0.80, 1.00),
        ("∑", "∆"): (0.93, 1.12),
    }
    characters = dict.fromkeys(c for pair in pairs for c in pair)
    for file in binaries():
        tt, font, _ = load(file)
        for w in weights(tt, step=1):
            font.set_variations({"wght": w})
            ink = {c: stroke_proxy(upright(tt, font, c)[0][1]) for c in characters}
            for (a, b), (low, high) in pairs.items():
                ratio = ink[a] / ink[b]
                assert low <= ratio <= high, (file, w, a, b, ratio)
            for base, variant in [("Ʒ", "Ǯ"), ("ʒ", "ǯ"), ("Ω", "Ω")]:
                alternate = upright(tt, font, variant)[0][1]
                body = max(alternate.contours, key=lambda q: abs(q.area))
                assert abs(stroke_proxy(body) / ink[base] - 1) < 0.01, (file, w, variant)
