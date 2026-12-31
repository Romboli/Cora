"""Exercise kerning, mark positioning, ligatures and fraction substitutions.

Part of the font QA suite. Run python -m pytest tests/test_opentype.py.
"""

import unicodedata as ud
from functools import cache, partial

import pathops
from font_support import binaries, load, named, outlines, positioned, weights


def test_opentype():
    for file in binaries():
        t, font, _ = load(file)
        shape = partial(named, t, font)

        def paths(text, **opts):
            return outlines(font, positioned(font, text, **opts))

        def kern(text):
            return shape(text)[0][1] - shape(text, kern=False)[0][1]

        for w in weights(t):
            font.set_variations({"wght": w})

            for s in ["y̨", "Y̨", "ą̊", "Ą̊"]:
                parts = list(paths(s))
                if "å" in s or "Å" in s:
                    assert shape(s)[0][0].endswith("ogonek") and shape(s)[1][0] == "uni030A"
                    continue
                if len(parts) == 2:
                    overlap = pathops.op(*parts, pathops.PathOp.INTERSECTION)
                    assert abs(overlap.area) > 1, (file, w, s, overlap.area)
                else:
                    assert len(parts) == 1, (file, w, s)
            for s in ["fl̈", "ffl̈"]:
                for state in [0, 1]:
                    seq = shape(s, liga=state)
                    assert len(seq) == (2 if state else len(s))
                    assert all(abs(a - b) <= 1 for a, b in zip(seq[-1][2:], shape("l̈")[-1][2:])), (
                        file,
                        w,
                        s,
                        seq,
                    )
            for pre in "TVY":
                assert kern(pre + "A") < 0
                for a in "ÁÀÂÃÄÅ":
                    assert kern(pre + a) == kern(pre + "A"), (file, w, pre, a)
            assert kern("T,") == kern("T.") < 0
            for pair in ["“A", "A”", "‘A", "A’", "L’", "’Á"]:
                assert kern(pair) < 0, (file, w, pair)
            for ch in "+−×÷=≠≈<>≤≥±":
                _, y0, _, y1 = next(paths(ch)).bounds
                assert abs((y0 + y1) / 2 - 306) <= 2, (file, w, ch, y0, y1)
            for tag in ["sups", "subs", "numr", "dnom"]:
                opt = {tag: 1}
                assert shape("123", **opt) == shape("123", pnum=1, **opt) != shape("123")
                if tag in ["sups", "subs"]:
                    assert shape("1−2", pnum=1, **opt) == shape("1-2", **opt)
            for tag, reference in (("sups", "⁽⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁾"), ("subs", "₍₀₁₂₃₄₅₆₇₈₉₊₋₌₎")):
                for options in ({}, {"pnum": 1}, {"tnum": 1}):
                    assert shape("(0123456789+−=)", **{tag: 1}, **options) == shape(reference), (
                        file,
                        w,
                        tag,
                        options,
                    )
            for c in "¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞":
                s = ud.normalize("NFKD", c)
                assert (
                    shape(c, frac=1)
                    == shape(s, frac=1)
                    == shape(s.replace("⁄", "/"), frac=1, pnum=1)
                ), (file, w, c)
            for prop in [0, 1]:
                for s in ["1/2/3", "22/10/2026", "12345/123456/7/89", "1⁄2⁄3"]:
                    assert shape(s, frac=1, pnum=prop) == shape(
                        s, frac=0, numr=0, dnom=0, pnum=prop
                    ), (file, w, s)
                assert [g.split(".")[-1] for g, *_ in shape("12/34", frac=1, pnum=prop)] == [
                    "num",
                    "num",
                    "compact",
                    "den",
                    "den",
                ]
                assert (
                    len(
                        [
                            g
                            for g, *_ in shape("1/2 3/4", frac=1, pnum=prop)
                            if g == "fraction.compact"
                        ]
                    )
                    == 2
                )


def test_fraction_boundaries():
    """Automatic U+2044 and explicit fractions must compose across amount boundaries."""
    for file in binaries():
        tt, font, _ = load(file)
        shape = partial(named, tt, font)
        for w in weights(tt):
            font.set_variations({"wght": w})
            for options in ({}, {"pnum": 1}, {"tnum": 1}):
                fragment = cache(partial(shape, **options))
                for sep in " \u00a0\u202f\u2009\u2007":
                    for left, right in [
                        ("1⁄2", "123⁄456"),
                        ("1⁄2", "345%"),
                        ("1⁄2", "100‰"),
                        ("1⁄2", "100,00000%"),
                        ("1⁄2", "100.123456789" + sep + "‰"),
                        ("R$ 10,00", "1000⁄1001"),
                        ("1⁄2", "345,67%"),
                        ("1⁄2", "345.67 %"),
                        ("1⁄2", "345,6" + sep + "%"),
                        ("1⁄2", "345,678%"),
                        ("1⁄2", "345.6789" + sep + "%"),
                        ("12⁄34", "123⁄4"),
                        ("1⁄234", "567⁄89"),
                        ("1⁄2345", "678⁄9"),
                        ("1⁄2", "3456⁄7"),
                        ("1⁄2 123⁄456", "789⁄012"),
                    ]:
                        text = left + sep + right
                        expected = fragment(left) + fragment(sep) + fragment(right)
                        assert sum(g[0] == "fraction.compact" for g in expected) == text.count("⁄")
                        for sample, features in (
                            (text, {}),
                            (text, {"frac": 1}),
                            (text.replace("⁄", "/"), {"frac": 1}),
                        ):
                            assert shape(sample, **features, **options) == expected, (
                                file,
                                w,
                                sample,
                                options,
                            )
                    for prefix, fraction in (("12,5⁄100", "123⁄4"), ("1" + sep + "234⁄5", "678⁄9")):
                        sample = prefix + sep + fraction
                        for bar, features in (("⁄", {}), ("/", {"frac": 1})):
                            actual = shape(sample.replace("⁄", bar), **features, **options)
                            expected = shape(
                                prefix.replace("⁄", bar) + sep, frac=0, numr=0, dnom=0, **options
                            ) + fragment(fraction)
                            assert actual == expected, (file, w, sample, bar, options)
                for grouped in ("1 234 567⁄8", "1 234 567 890⁄9"):
                    assert shape(grouped, frac=1, **options) == shape(
                        grouped, frac=0, numr=0, dnom=0, **options
                    )
                for text in ("1⁄2 345", "1 234⁄5", "1⁄2 000 000", "01/02/2026", "12,5/100"):
                    assert shape(text, **options) == shape(
                        text, frac=0, numr=0, dnom=0, **options
                    ), (file, w, text)


def test_feature_interactions():
    for file in binaries():
        tt, font, _ = load(file)
        shape = partial(named, tt, font)
        for w in weights(tt):
            font.set_variations({"wght": w})
            assert shape("0123456789", pnum=1, tnum=1) == shape("0123456789", tnum=1)
            stacked = shape("q̈́")
            assert stacked[2][3] > stacked[1][3] > 0 and stacked != shape("q̈́", mkmk=0)
            assert stacked != shape("q̈́", mark=0)
            assert shape("i̱̇")[0][0] == "dotlessi" and shape("i̱̇") != shape("i̱̇", ccmp=0)
            for lang, sample in (("wo", "Ŋ"), ("ca", "l·l"), ("ro", "Şţ")):
                localized = shape(sample, lang)
                assert localized != shape(sample, lang, locl=0)
                assert localized == shape(sample, lang, liga=0)


def test_decimal_scripts_and_imported_ligatures():
    for file in binaries():
        tt, font, _ = load(file)
        for w in weights(tt):
            font.set_variations({"wght": w})
            for tag in ("sups", "subs"):
                for separator in ",.":
                    text = "−1" + separator + "5"
                    run = positioned(font, text, **{tag: 1})
                    _, one, punctuation, five = outlines(font, run)
                    # The bottom of the dot is the numeral baseline. The comma descends below it.
                    baseline = one.bounds[1]
                    assert abs(five.bounds[1] - baseline) < 20
                    assert (
                        -90 < punctuation.bounds[1] - baseline < 20
                        and punctuation.bounds[3] > baseline + 30
                    ), (file, w, tag, text)
            for lig in "ﬁﬃ":
                for mark in "̣̱":
                    for state in (0, 1):
                        simple = named(tt, font, lig + "́", liga=state)
                        stacked = named(tt, font, lig + mark + "́", liga=state)
                        assert simple[0][0].endswith(".nd") and stacked == [
                            simple[0],
                            stacked[1],
                            simple[1],
                        ], (file, w, stacked)
                        assert stacked[1][0] in {"dotbelowcomb", "macronbelow.narrow"}
