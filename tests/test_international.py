"""Check language samples, combining marks, numeral grouping and small-size grids.

Part of the font QA suite. Run python -m pytest tests/test_international.py.
"""

import io
import re
import unicodedata as ud
from functools import partial

import freetype as ft
import gflanguages as gf
import pathops
from corpus import corpus, language_tag
from font_support import binaries, load, positioned, weights
from font_support import outlines as paths
from fontTools.ttLib import TTFont
from metadata import PS


def test_editorial_coverage():
    sections = dict(corpus()[0])
    for title in (
        "The five past five",
        "Service agreement",
        "Field notes",
        "Diacritics",
        "Numbers",
        "Spacing",
        "Symbols",
    ):
        assert any(text.strip() for _, text in sections[title]), title
    assert any(
        lang == "pt-BR" and text.startswith("[j] {j}") for lang, text in sections["Punctuation"]
    )
    for title, languages in {
        "Letters and translation": "ca cs de en es fi fr hu is it nl pl ro sv sw tr vi yo",
        "Context": "ca cs ee el en es ha is lt nl pt pt-BR ro se sk sr tr vi wo yo",
    }.items():
        assert set(languages.split()) <= {lang for lang, text in sections[title] if text.strip()}, (
            title
        )


def test_international():
    def separate(left, right, text):
        for a in left:
            for b in right:
                area = abs(pathops.op(a, b, pathops.PathOp.INTERSECTION).area)
                assert area < 1, (file, w, text, area)

    def neighbours():
        # Exclude intentional joins within a letter, e.g. i and its cedilla.
        for a in "i̱ í̱ i̧ í̧ fi̧ ḭ́ į̄ q́ i̭ l̰ i̮ l̮ I̭ t̰".split():
            for b in "jȷĵǰ":
                paths = list(outlines(shape(a + b)))
                separate(paths[:-1], paths[-1:], a + b)
        for a, b in [("ị̃", "ị̃"), ("T", "ị̃"), ("ị̄", "ị̂")]:
            paths = list(outlines(shape(a + b)))
            cut = len(shape(a))
            separate(paths[:cut], paths[cut:], a + b)
        for a, b in [("Ọ̀YỌ́", "ỌYỌ́"), ("q́j", "qj"), ("A̱V", "AV"), ("A̱’", "A’")]:
            assert shape(a)[0][1] == shape(b)[0][1] != shape(b, kern=False)[0][1], (file, w, a)

    def numbers():
        for prop in [0, 1]:
            for bar in "/⁄":
                for sep in "     ’'.,":
                    group = "000" if sep not in ".," else "4"
                    for text in [
                        "1" + sep + group + bar + "2",
                        "1" + bar + "2" + sep + group,
                        "1" + sep + group + bar + "2" + sep + group,
                    ]:
                        for on in [False, True]:
                            run = shape(text, pnum=prop, **({"frac": 1} if on else {}))
                            names = [tt.getGlyphName(g[0]) for g in run]
                            assert not any(
                                n.endswith((".num", ".den", ".compact")) for n in names
                            ), (text, names)
                for text in ["1 1" + bar + "2", "1" + bar + "2 3" + bar + "4"]:
                    names = [tt.getGlyphName(g[0]) for g in shape(text, pnum=prop, frac=1)]
                    assert names.count("fraction.compact") == text.count(bar), (text, names)

    def bitmap(c):
        face.load_char(c, ft.FT_LOAD_RENDER)
        b = face.glyph.bitmap
        return face.glyph.bitmap_left, face.glyph.bitmap_top, b.width, b.rows, bytes(b.buffer)

    def grid():
        for size in range(8, 14):
            face.set_pixel_sizes(0, size)
            for pair in ["ǗǛ", "ˆˇ", "ǖṻ", "ȬṎ", "ĥȟ"]:
                a, b = pair[0], pair[1]
                assert bitmap(a) != bitmap(b), (file, size, a, b)
        if w >= 700:
            for size in range(12, 49):
                face.set_pixel_sizes(0, size)
                _, _, width, height, data = bitmap("€")
                col = [data[k * width + width // 2] for k in range(height // 4, height * 2 // 3)]
                assert (
                    col.count(255) < 4
                    or min(col[col.index(255) : len(col) - col[::-1].index(255)]) < 255
                ), (file, size)

    chars = set(map(chr, TTFont(f"fonts/ttf/{PS}-Regular.ttf").getBestCmap()))
    inventory = set()
    samples = set()
    languages = set()
    for lang in gf.LoadLanguages().values():
        if lang.script != "Latn":
            continue
        for pair in re.findall(r"\{([^}]+)\}", lang.exemplar_chars.base):
            if any(ud.combining(m) for m in pair) and set(pair) <= chars:
                inventory.add((pair, language_tag(lang)))
                languages.add(lang.language)
        for field, value in lang.sample_text.ListFields():
            text = ud.normalize("NFC", " ".join(value.split()))
            if field.name != "note" and text and set(text) <= chars:
                samples.add((language_tag(lang), text))
    print(len(inventory), len(samples))
    assert len(inventory) >= 2520 and len({p for p, _ in inventory}) >= 614 and len(samples) >= 4371
    ordered = sorted(inventory)
    forms = [(lang, text, ud.normalize("NFD", text)) for lang, text in sorted(samples)]
    count = 0
    for file in binaries():
        tt, font, raw = load(file)
        shape = partial(positioned, font)
        outlines = partial(paths, font)
        variable = "fvar" in tt
        if variable and file.suffix == ".ttf":
            for w in sorted(set(weights(tt, 10)) - set(weights(tt))):
                font.set_variations({"wght": w})
                neighbours()
            font.set_variations({"wght": 400})
            for lang, text, decomposed in forms:
                actual = shape(text, lang)
                if text == decomposed:
                    continue
                assert actual == shape(decomposed, lang), (
                    file,
                    lang,
                    text,
                )
        if not variable:
            w = tt["OS/2"].usWeightClass
            face = ft.Face(io.BytesIO(raw))
            grid()
        for w in weights(tt):
            font.set_variations({"wght": w})
            count += 1
            neighbours()
            numbers()
            # A horn belongs to the shoulder even when the base already has accents.
            for letter in "CGḈḠ":
                base, horn = outlines(shape(letter + "̛"))
                join = pathops.op(base, horn, pathops.PathOp.INTERSECTION)
                assert abs(join.area) > 1 and horn.bounds[1] > 500, (file, w, letter)
            shape("Əliyev ə", "az")
            limit = min(tt["OS/2"].usWinAscent, 1350 + next(outlines(shape("ỵ"))).bounds[1] - 1)
            seen = set()
            for text, lang in ordered:
                run = tuple(shape(text, lang))
                if run in seen:
                    continue
                seen.add(run)
                shapes = list(outlines(run))
                for i, q in enumerate(shapes):
                    assert -369 <= q.bounds[1] and q.bounds[3] <= limit, (
                        file,
                        w,
                        text,
                        q.bounds,
                        limit,
                    )
                    attached = tt.getGlyphName(run[i][0]) in {
                        "uni0327",
                        "cedilla.narrow",
                        "uni0328",
                        "uni031B",
                    }
                    separate([q], shapes[int(attached) : i], (lang, text))
    assert count > 0
    print(
        count,
        len(inventory),
        len(languages),
        len(samples),
        len({k for k, s in samples}),
        ft.version(),
    )
