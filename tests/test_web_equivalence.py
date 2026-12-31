"""Compare desktop and web composition, normalization and glyph metrics.

Part of the font QA suite. Run python -m pytest tests/test_web_equivalence.py.
"""

import io
import pytest
from fontTools.ttLib.tables._g_l_y_f import Glyph
import unicodedata as ud
from pathlib import Path

import uharfbuzz as hb
from font_support import positioned as shape, weights
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont


def test_web_equivalence():
    root = Path("fonts")
    runs = compositions = positions = 0
    for path in sorted(root.glob("*/*.ttf")):
        f = TTFont(path)
        web = TTFont(root / "webfonts" / (path.stem + ".woff2"))
        web.flavor = None
        data = io.BytesIO()
        web.save(data)
        desktop = hb.Font(hb.Face(path.read_bytes()))
        browser = hb.Font(hb.Face(data.getvalue()))
        assert f.getGlyphOrder() == web.getGlyphOrder(), path
        cm = f.getBestCmap()
        assert cm == web.getBestCmap()
        chars = [chr(cp) for cp in cm]
        forms = [(c, ud.normalize("NFD", c)) for c in chars if ud.normalize("NFD", c) != c]
        for c in chars:
            name = cm[ord(c)]
            if not c.isspace() and ud.category(c) != "Cf":
                assert f["glyf"][name].numberOfContours, (path, c)
            if ud.category(c) == "Mn":
                assert f["hmtx"][name][0] == 0, (path, c)
        for w in weights(f, 10):
            runs += 1
            for font in (desktop, browser):
                font.set_variations({"wght": w})
            check_outlines(path, w, desktop, browser, f.getGlyphOrder())
            for c, nfd in forms:
                single = shape(desktop, c)
                decomposed = shape(desktop, nfd)
                assert single == shape(browser, c) and decomposed == shape(browser, nfd)
                if len(nfd) == 1 or c == "Å":
                    # Distinct Unicode entries with the same ink and metrics as their normalized forms.
                    assert single[0][1:] == decomposed[0][1:]
                    pens = [RecordingPen(), RecordingPen()]
                    for pen, run in zip(pens, [single, decomposed]):
                        desktop.draw_glyph_with_pen(run[0][0], pen)
                    assert pens[0].value == pens[1].value
                else:
                    assert single == decomposed, (path, w, c, nfd)
                assert all(g[0] for g in single)
                compositions += 1
            for text in [
                " ".join(chars),
                "AVA ÀV Tê Tó Tô TÁ Água fi ffi fì ǥǰ ṱj įj yy rv [j AÇÃO amanhã",
                "0O 01 1990 R$ 1.020,00 çã ãõ Ü Ý Ắ ệ Ơ ướ ễ ỵ ả ồ ɔ̌ x̂ N̰",
            ]:
                first = shape(desktop, text)
                assert first == shape(browser, text) and all(g[0] for g in first), (path, w)
                positions += len(first)
    print(
        runs,
        "instances",
        compositions,
        "canonical comparisons",
        positions,
        "desktop/web glyph positions",
    )


def check_outlines(path, w, desktop, browser, names):
    # HarfBuzz draws decomposed outlines, including unencoded alternates.
    for gid, name in enumerate(names):
        left, right = RecordingPen(), RecordingPen()
        desktop.draw_glyph_with_pen(gid, left)
        browser.draw_glyph_with_pen(gid, right)
        assert left.value == right.value, (path, w, name)


def test_empty_web_outline():
    path = next(Path("fonts/webfonts").glob("*-Regular.woff2"))
    font = TTFont(path)
    desktop = hb.Font(hb.Face((Path("fonts/ttf") / path.with_suffix(".ttf").name).read_bytes()))
    font.flavor = None
    font["glyf"]["Q"] = Glyph()
    raw = io.BytesIO()
    font.save(raw)
    with pytest.raises(AssertionError, match="'Q'"):
        check_outlines(path, 400, desktop, hb.Font(hb.Face(raw.getvalue())), font.getGlyphOrder())
