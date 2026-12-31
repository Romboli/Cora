"""Keep both sharp S apertures open across the axis.

Part of the font QA suite. Run python -m pytest tests/test_sharp_s.py.
"""

from pathlib import Path

from font_support import weights
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont


def test_sharp_s():
    gaps = []
    for path in sorted(Path("fonts").glob("*/*.ttf")):
        font = TTFont(path)
        shear = 0.165 if font["post"].italicAngle else 0
        for w in weights(font):
            glyphs = font.getGlyphSet(location={"wght": w})
            for ch, limit in [("ß", 54), ("ẞ", 63)]:
                pen = DecomposingRecordingPen(glyphs)
                glyphs[font.getBestCmap()[ord(ch)]].draw(pen)
                assert sum(op == "moveTo" for op, _ in pen.value) == 1, (path, w, ch)
                points = [
                    (x - shear * y, y)
                    for op, args in pen.value
                    if op in ("moveTo", "lineTo", "qCurveTo")
                    for x, y in [args[-1]]
                ]
                stem = max(x for x, y in points if abs(y) < 1)
                terminal = min(x for x, y in points if x > stem + 1 and -13 <= y <= 40)
                gap = terminal - stem
                assert gap >= limit, (path, w, ch, gap)
                gaps.append(gap)
    assert gaps
    print("Sharp S apertures:", len(gaps), "minimum", round(min(gaps), 2))
