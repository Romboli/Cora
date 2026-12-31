"""Protect the declared repertoire, localized forms, diacritics and symbols.

Part of the font QA suite. Run python -m pytest tests/test_languages.py.
"""

import unicodedata as ud
from pathlib import Path

import pathops
from font_support import binaries, load, named, outlines, positioned, weights
from gflanguages import LoadLanguages, parse


def repertoire():
    points: set[int] = set()
    for line in Path("tests/data/repertoire.txt").read_text().splitlines():
        ends = line.removeprefix("U+").split("-")
        points.update(range(int(ends[0], 16), int(ends[-1], 16) + 1))
    return points


def test_language_forms():
    base = repertoire()
    ewe = next(language for language in LoadLanguages().values() if language.id == "ee_Latn")
    cases = 0
    for p in binaries():
        t, f, _ = load(p)
        cm = t.getBestCmap()
        assert set(cm) == base, (p, set(cm) ^ base)
        assert parse(ewe.exemplar_chars.base) <= set(map(chr, cm))
        for w in weights(t):
            f.set_variations({"wght": w})

            def shape(text, lang="pt", **opts):
                return named(t, f, text, lang, **opts)

            def width(text, lang="pt"):
                return sum(i[1] for i in shape(text, lang))

            def ink(c):
                gs = t.getGlyphSet(location={"wght": w})
                q = pathops.Path()
                gs[cm[ord(c)]].draw(q.getPen())
                q.simplify(clockwise=True)
                return q

            for ch in "ƠỚỜỞỠỢ":
                assert len(ink(ch)) == (2 if ch == "Ơ" else 3), (p, w, ch, len(ink(ch)))
            for ch, n in zip("ƝɲɖƑƒƔɣƲʋ℮", [1, 1, 2, 1, 1, 2, 2, 1, 1, 2]):
                assert len(ink(ch)) == n, (p, w, ch, len(ink(ch)))
            for a, b in [("Ω", "Ω"), ("µ", "μ")]:
                assert list(ink(a)) == list(ink(b)) and width(a) == width(b)
            for a, b in [("0", "‒"), ("⁺", "⁻"), ("₊", "₋"), ("∗", "+")]:
                assert width(a) == width(b), (p, w, a, b)

            def cy(c):
                return sum(ink(c).bounds[1::2]) / 2

            for a, b in [("⁺", "⁻"), ("₊", "₋"), ("∗", "+")]:
                assert abs(cy(a) - cy(b)) < 2, (p, w, a, b, cy(a), cy(b))
            assert abs(ink("i").bounds[3] - ink("j").bounds[3]) < 2
            for k, feature, count in [("a", "ss01", 26), ("l", "ss02", 7)]:
                chars = [
                    chr(c) for c in cm if ud.normalize("NFD", chr(c)).startswith(k) and chr(c) != k
                ]
                assert len(chars) == count
                opts = {feature: True}
                for ch in chars:
                    run = shape(ch, **opts)
                    assert run == shape(ch) == shape(ud.normalize("NFD", ch), **opts), (
                        p,
                        w,
                        ch,
                        run,
                    )
                for m in ("\u030b", "\u0330"):
                    attached = shape(k + m, **opts)
                    assert attached[-1][2:] != (0, 0), (p, w, k, m, attached)
            assert shape("l̈", ss02=True)[1][3] > 700
            for x in ("fl", "ffl", "ŀ"):
                assert shape(x, ss02=True) == shape(x)
            assert shape("ŞşŢţ", "ro") == shape("ȘșȚț", "ro")
            assert shape("Şş", "tr") == shape("Şş", "pt") != shape("Şş", "ro")
            assert shape("Ŋ", "wo")[0][0] == "Eng.wlf" and shape("Ŋ", "se")[0][0] == "Eng"
            for c, k in [("l", "ŀ"), ("L", "Ŀ")]:
                pair = c + "·" + c
                assert width(pair, "ca") < width(pair, "pt")
                assert abs(width(pair, "ca") - width(k + c, "ca")) <= 2, (p, w, pair)
            for lang in ("tr", "az"):
                for prefix in ("f", "ff"):
                    for liga in (False, True):
                        for char in ("i", "ı"):
                            text = prefix + char
                            paths = outlines(f, positioned(f, text, lang, liga=liga))
                            dots = sum(c.bounds[1] > 500 for q in paths for c in q.contours)
                            assert dots == int(char == "i"), (p, w, text, lang, liga)
            assert "periodcentered.catl" in [g[0] for g in shape("el·líptic", "ca-ES")]
            assert shape("l·L L·l m·m", "ca") == shape("l·L L·l m·m")
            assert shape("ştiinţă", "ro-RO") == shape("știință", "ro-RO")
            assert shape("ştiinţă", "tr") != shape("știință", "tr")
            assert shape("Ŋaal", "wo-SN")[0][0] == "Eng.wlf"
            assert 0 < width("\u202f", "fr") < width(" ", "fr")
            assert width("\u00a0", "pt-BR") == width(" ", "pt-BR")
            cases += 1
    assert cases > 0
    print(cases, "language and symbol settings OK")


def test_case_pairs():
    # Technical symbols can be case-converted by all-caps headings and search.
    for file in binaries():
        t, font, _ = load(file)
        repertoire = set(map(chr, t.getBestCmap()))
        for transform in (str.upper, str.lower, str.title, str.casefold):
            missing = {
                ch: transform(ch) for ch in repertoire if not set(transform(ch)) <= repertoire
            }
            assert not missing, (file, transform.__name__, missing)
        for text in ("10 µm", "10 μm", "2π", "10 Ω", "10 Ω", "Ⓓ"):
            for transform in (str.upper, str.lower, str.casefold):
                sample = transform(text)
                named(t, font, sample)
        for w in weights(t):
            font.set_variations({"wght": w})

            def drawing(c):
                return next(outlines(font, positioned(font, c)))

            assert list(drawing("Μ")) == list(drawing("M"))
            assert named(t, font, "Ⓓ")[0][1] == named(t, font, "ⓓ")[0][1]
            for c, count in [("ⓓ", 4), ("Π", 1), ("ω", 1)]:
                ink = drawing(c)
                ink.simplify()
                assert len(ink) == count, (file, w, c)
