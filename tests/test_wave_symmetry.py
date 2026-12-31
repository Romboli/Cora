"""Check rotation and alignment of tilde and approximation signs.

Part of the font QA suite. Run python -m pytest tests/test_wave_symmetry.py.
"""

from math import ceil, dist
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont


class SamplePen(BasePen):
    # Compare actual curves. Overlap removal can eliminate redundant nodes.
    def __init__(self):
        super().__init__(None)
        self.parts = []

    def _moveTo(self, p):
        self.parts.append([p])

    def _lineTo(self, p):
        a = self.parts[-1][-1]
        n = max(1, ceil(dist(a, p)))
        self.parts[-1].extend(
            (a[0] + (p[0] - a[0]) * i / n, a[1] + (p[1] - a[1]) * i / n) for i in range(1, n + 1)
        )

    def _qCurveToOne(self, b, c):
        a = self.parts[-1][-1]
        n = max(1, ceil(2 * max(dist(a, b), dist(b, c))))
        for i in range(1, n + 1):
            t = i / n
            self.parts[-1].append(
                tuple((1 - t) ** 2 * a[k] + 2 * t * (1 - t) * b[k] + t * t * c[k] for k in range(2))
            )

    def _closePath(self):
        self._lineTo(self.parts[-1][0])


def contours(f, c):
    pen = SamplePen()
    f["glyf"][f.getBestCmap()[ord(c)]].draw(pen, f["glyf"])
    parts = []
    for xy in pen.parts:
        xs, ys = zip(*xy)
        cx = (min(xs) + max(xs)) / 2
        cy = (min(ys) + max(ys)) / 2
        result = [(x - cx, y - cy) for x, y in xy]
        for x, y in result:
            assert any(abs(x + u) <= 2 and abs(y + v) <= 2 for u, v in result), (c, x, y)
        parts.append((cy, result))
    return parts


def similar(a, b):
    assert a and b
    for x, y in a:
        assert any(abs(x - u) <= 2 and abs(y - v) <= 2 for u, v in b)


def test_wave_symmetry():
    for path in sorted(Path("fonts/ttf").glob("*.ttf")):
        f = TTFont(path)
        upper = contours(f, "\u0303")[0][1]
        similar(upper, contours(f, "˜")[0][1])
        below = contours(f, "\u0330")[0][1]
        if not f["post"].italicAngle:
            for outline, width in ((upper, 358), (below, 310)):
                xs = [x for x, y in outline]
                assert abs(max(xs) - min(xs) - width) <= 2, path
        low, high = sorted(contours(f, "≈"))
        similar(low[1], high[1])
        assert abs(high[0] - low[0] - 190) <= 1
        assert abs(contours(f, "~")[0][0] - (low[0] + high[0]) / 2) <= 1
    print("Wave symmetry and alignment OK")
