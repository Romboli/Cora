"""Check accented pair widths, line spacing and fractional figure positioning.

Part of the font QA suite. Run python -m pytest tests/test_spacing.py.
"""

from functools import partial

from fontTools.otlLib.builder import buildPairPosGlyphs, buildValue
from fontTools.ttLib import TTFont
from metadata import PS
from spacing import audit
import pathops
from font_support import binaries, load, named, outlines, positioned, weights


def test_spacing():
    fractions: dict[tuple[bool, int, str], int] = {}
    for file in binaries():
        t, font, _ = load(file)
        shape = partial(named, t, font)

        def paths(text, **opts):
            return outlines(font, positioned(font, text, **opts))

        def width(s, **opts):
            return sum(a for _, a, _, _ in shape(s, **opts))

        def kern(s):
            return width(s) - width(s, kern=False)

        for w in weights(t):
            font.set_variations({"wght": w})

            for pair in ["T-shirt", "micro-ondas", "arco-íris", "guarda-chuva"]:
                assert len({width(pair.replace("-", h)) for h in "-‐‑"}) == 1
            for cap in "TVWY":
                assert kern(cap + "á") == kern(cap + "a") < 0
            for pair in ("L'", "'Á", "V…", "„V", "„J", "A“"):
                assert kern(pair) < 0, (file, w, pair)
            for pair, plain in (
                ("Pã", "Pa"),
                ("Pè", "Pe"),
                ("Fá", "Fa"),
                ("Fê", "Fe"),
                ("Fö", "Fo"),
            ):
                assert kern(pair) == kern(plain) < 0, (file, w, pair)
            assert kern("L’") == kern("L”") == -35
            assert kern("LʼÁgua") == kern("L’Água") == -85
            for text in ["i̱i̱", "i̱j", "a̱a̱", "i̱g", "i̱y"]:
                x = list(paths(text))
                for i, p in enumerate(x):
                    for q in x[:i]:
                        assert abs(pathops.op(p, q, pathops.PathOp.INTERSECTION).area) < 1, (
                            file,
                            w,
                            text,
                        )
            for text in ["i̱̇", "j̱́", "fi̱̇", "ffi̱̇"]:
                assert shape(text)[-3][0] in ("dotlessi", "uni0237"), (file, w, text, shape(text))
            for text in ["7,5/10", "1.234/5.678", "50/2,5", "12,5/100", "03/07/2026"]:
                for prop in (0, 1):
                    assert shape(text, frac=1, pnum=prop) == shape(text, frac=0, pnum=prop), (
                        file,
                        w,
                        text,
                    )
            assert shape("1/2–3/4", frac=1)[-1][0] == "four.den"
            for c in ["⁺⁼⁻", "₊₌₋"]:
                ys = [(q.bounds[1] + q.bounds[3]) / 2 for q in paths(c)]
                assert max(ys) - min(ys) <= 1.5, (file, w, c, ys)
                assert len(set(map(width, c))) == 1
            for a, b in [(0, 1), (3, 4)]:
                pp = list(paths("44/44", frac=1))
                assert pp[b].bounds[0] - pp[a].bounds[2] > 30 or "Italic" in file.name
                assert (
                    pathops.op(
                        pp[a], pp[b].transform(1, 0, 0, 1, -30, 0), pathops.PathOp.INTERSECTION
                    ).area
                    == 0
                )
            advance = t["hhea"].ascent - t["hhea"].descent
            assert advance == 1350
            assert next(paths("ỵ")).bounds[1] + advance > next(paths("Ồ")).bounds[3]
            if w % 100 == 0:
                for c in "¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞":
                    assert width(c) == width(c, frac=True), (file, w, c)
                    key = ("Italic" in file.name, w, c)
                    assert fractions.setdefault(key, width(c)) == width(c)


def test_large_negative_kerning(tmp_path):
    font = TTFont(f"fonts/ttf/{PS}-Regular.ttf")
    advance, bearing = font["hmtx"]["N"]
    font["hmtx"]["N"] = advance - 225, bearing
    lookup = next(t for t in font["GPOS"].table.LookupList.Lookup if t.LookupType == 2)
    lookup.SubTable[:0] = buildPairPosGlyphs(
        {
            ("N", "N"): (buildValue({"XAdvance": 250}), None),
            ("H", "H"): (buildValue({"XAdvance": -200}), None),
            ("Eng.wlf", "H"): (buildValue({"XAdvance": -180}), None),
            ("uni207B", "uni208B"): (buildValue({"XAdvance": -100, "YPlacement": -400}), None),
        },
        font.getReverseGlyphMap(),
    )
    path = tmp_path / "mutant.ttf"
    font.save(path)
    _, pairs = next(audit(path, [400]))
    assert pairs["kern-off:NN"] < 0 and "NN" not in pairs
    assert pairs["HH"] < 0
    assert pairs["wo:ŊH"] < 0
    assert pairs["⁻₋"] < 0


def test_mixed_style_boundaries():
    # Font switches break the shaping run, so no pair kerning can help here.
    for italic in binaries():
        if "Italic" not in italic.stem:
            continue
        stem = italic.stem.replace("Italic", "")
        if stem.endswith("-"):
            stem += "Regular"
        roman = italic.with_stem(stem.replace("-[", "["))
        tt, emphasis, _ = load(italic)
        _, plain, _ = load(roman)
        for w in weights(tt, 1):
            for font in (plain, emphasis):
                font.set_variations({"wght": w})

            def check(first, second, left, right):
                run = positioned(first, left)
                edge = list(outlines(first, run))[-1]
                start = next(outlines(second, positioned(second, right)))
                x = sum(item[1] for item in run)
                for inset in (0, 12):
                    shifted = start.transform(1, 0, 0, 1, x - inset, 0)
                    area = pathops.op(edge, shifted, pathops.PathOp.INTERSECTION).area
                    assert abs(area) < 0.01, (italic, w, left, right, inset)

            for letter in "ĨḹĴ":
                for closer in ")]}":
                    check(emphasis, plain, letter, closer)
            if w % 5 == 0:
                for opener in "([{":
                    for letter in "jȷĵǰ":
                        check(plain, emphasis, opener, letter)
                for left, right in (
                    ("f", "ǰ"),
                    ("ff", "ǰ"),
                    ("fi", "ǰ"),
                    ("ffi", "ǰ"),
                    ("T", "Π"),
                    ("Π", "T"),
                ):
                    check(emphasis, plain, left, right)
