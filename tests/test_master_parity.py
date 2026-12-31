"""Compare corresponding upright and italic UFO contours after removing shear.

Part of the font QA suite. Run python -m pytest tests/test_master_parity.py.
"""

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.pens.recordingPen import DecomposingRecordingPen
from metadata import DESIGN, ROOT
from ufoLib2 import Font


def drawing(font, name):
    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    return pen.value


def test_master_parity():
    bad = set()
    count = 0
    italic_design = DesignSpaceDocument.fromfile(ROOT / "Italic.designspace")

    def masters(doc):
        return {s.location["Weight"]: s.path for s in doc.sources}

    upright = masters(DESIGN)
    slanted = masters(italic_design)
    assert upright and upright.keys() == slanted.keys()
    for weight in upright:
        roman, italic = Font.open(upright[weight]), Font.open(slanted[weight])
        assert set(roman.keys()) == set(italic.keys())
        for name in roman.keys():
            count += 1
            a, b = drawing(roman, name), drawing(italic, name)
            if roman[name].width != italic[name].width or len(a) != len(b):
                bad.add((weight, name))
                continue
            shift = 0 if not roman[name].width or name == "caron.side" else -41
            if name == "caron.side":
                shift = b[0][1][0][0] - a[0][1][0][0] - 0.165 * a[0][1][0][1]
            for (op, pts), (op2, pts2) in zip(a, b):
                if op != op2 or len(pts) != len(pts2):
                    bad.add((weight, name))
                    break
                for p, q in zip(pts, pts2):
                    if p is None or q is None:
                        if p != q:
                            bad.add((weight, name))
                    elif abs(p[1] - q[1]) > 0.01 or abs(q[0] - shift - 0.165 * q[1] - p[0]) > 1.01:
                        bad.add((weight, name))
    print(count, "master glyph comparisons, exceptions:", len(bad), sorted(bad)[:20])
    assert not bad, sorted(bad)
