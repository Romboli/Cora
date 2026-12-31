"""Validate every desktop and web binary against metadata and core OpenType contracts.

Part of the font QA suite. Run python -m pytest tests/test_distribution.py.
"""

import unicodedata
from pathlib import Path

import glyphsets
import ots
from font_support import binaries, load, named, weights
from metadata import COPYRIGHT, FAMILY, NAME, STYLES, VERSION


def test_distribution():
    files = binaries()
    required = set(range(32, 127)) | set(range(160, 384))
    for group in ("GF_Latin_Core", "GF_Latin_Plus", "GF_Latin_Vietnamese"):
        required.update(glyphsets.unicodes_per_glyphset(group))
    required.discard(0xAD)
    assert Path("OFL.txt").read_text().splitlines()[0] == COPYRIGHT
    for p in files:
        ots.sanitize(str(p), capture_output=True, check=True)
        t, f, _ = load(p)
        cm = t.getBestCmap()
        assert required <= set(cm) and round(t["head"].fontRevision, 3) == float(VERSION)
        assert "zero.open" not in t.getGlyphOrder()
        assert not {"ss01", "ss02", "ss03"} & {
            r.FeatureTag for r in t["GSUB"].table.FeatureList.FeatureRecord
        }
        assert not any(g.endswith(".alt") for g in t.getGlyphOrder())
        for zero in ["zero", "zero.prop", "zero.num", "zero.den", cm[0x2070], cm[0x2080]]:
            assert t["glyf"][zero].numberOfContours == 3, (p, zero)
        assert 0xAD not in cm
        for c in "ďĽľť":
            g = t["glyf"][cm[ord(c)]]
            assert g.isComposite() and g.components[1].glyphName == "caron.side"
        assert t["OS/2"].fsType == 0
        assert (
            "SIL Open Font License" in t["name"].getDebugName(13)
            and t["name"].getDebugName(14) == "https://openfontlicense.org"
        )
        assert t["OS/2"].usWinAscent >= t["head"].yMax and t["OS/2"].usWinDescent >= -t["head"].yMin
        assert t["name"].getBestFamilyName() == NAME
        assert bool(t["head"].macStyle & 2) == ("Italic" in p.name)
        if "fvar" in t:
            assert [inst.coordinates["wght"] for inst in t["fvar"].instances] == list(STYLES)
        assert t["OS/2"].achVendID == FAMILY["vendor"]
        assert t["name"].getDebugName(5) == "Version " + VERSION
        assert t["name"].getDebugName(0) == COPYRIGHT
        for key, id in [("designer", 9), ("manufacturer", 8)]:
            assert t["name"].getDebugName(id) == FAMILY[key]

        def shape(text, **options):
            return [(name, advance) for name, advance, *_ in named(t, f, text, **options)]

        for w in weights(t):
            f.set_variations({"wght": w})
            for text in [
                "Ação, Coração, São João, à vista.",
                "Art. 5º, § 1º — R$ 1.081,50 © ® ™",
                "ÀÉÍÓÚ Çãêõú ñ Äë ÿ",
                "Tiếng Việt, Hà Nội, đường phố, Nguyễn, Ắ ễ ợ ờ ậ",
            ]:
                assert shape(text) == shape(unicodedata.normalize("NFD", text))
            assert len(set(a for _, a in shape("0123456789", tnum=True))) == 1
            assert len(set(a for _, a in shape("0123456789", pnum=True))) > 1
            assert sum(a for _, a in shape("1.111,11")) == sum(a for _, a in shape("7.777,77"))
            assert len(shape("ffi")) == 1 and len(shape("ffi", liga=False)) == 3
            assert shape("AV") != shape("AV", kern=False)
            assert shape("123/456", frac=True)[-1][0] == "six.den"
            assert shape("aãá lĺľ fl ffl", ss01=True, ss02=True) == shape(
                "aãá lĺľ fl ffl"
            ) and shape("0", ss03=True) == shape("0")
        if "fvar" in t:
            assert all(
                inst.postscriptNameID != 65535 and t["name"].getDebugName(inst.postscriptNameID)
                for inst in t["fvar"].instances
            )
        # Distinguish missing glyphs from hosted-subset delivery gaps.
        for cp in [0x302, 0x30C, 0x330, 0x331, 0x452]:
            name = cm[cp]
            assert name != ".notdef" and t["glyf"][name].numberOfContours != 0, (p, cp)
        if "fvar" in t:
            mapping = t["avar"].segments["wght"]
            assert all(mapping[x] == x for x in (-1, 0, 0.25, 0.5, 0.75, 1))
            assert all(a < b for a, b in zip(list(mapping.values()), list(mapping.values())[1:]))
