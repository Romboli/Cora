"""Check audited language boundaries, marks and inventory evidence.

Run with make test or python -m pytest tests/test_language_boundaries.py.
"""

import unicodedata

import pathops
from corpus import corpus
from font_support import binaries, load, outlines, positioned, weights


def test_inventory_evidence():
    rows = [r for r in corpus()[2] if r[2].startswith("Inventory")]
    assert len(rows) >= 619
    assert sum(bool(r[5]) for r in rows) >= 246
    assert sum(r[5] for r in rows) >= 2833
    assert not [(r[0], r[8:]) for r in rows if r[4] or r[8] or r[10] or r[11]]
    assert {r[0].split("_")[0] for r in rows if r[9]} <= set(
        "ach apd buc buw dzg gl gwd lkt lom luo mdt nus puu rif sba sms tcd tsb wdt xsm".split()
    )


def test_cluster_boundaries():
    cases = [
        ("bvi", "ï̃", "ï̃"),
        ("wok", "l̄", "l̄"),
        ("wok", "l̄", "L̄"),
        ("mhi", "Ị̃", "Ị̃"),
        ("bsq", "ĩ̌", "ĩ̌"),
        ("btt", "i᷆", "i᷅"),
        ("btt", "i᷅", "i᷆"),
        ("lee", "ĩ̌", "ĩ̌"),
    ]
    for file in binaries():
        tt, font, _ = load(file)
        for w in weights(tt, step=1):
            font.set_variations({"wght": w})
            for lang, a, b in cases:
                text = a + b
                run = positioned(font, text, lang)
                assert run == positioned(font, unicodedata.normalize("NFD", text), lang)
                assert len(run) == 4 and [x[1] == 0 for x in run] == [False, True, False, True]
                for kern in (True, False):
                    paths = list(outlines(font, positioned(font, text, lang, kern=kern)))
                    for left in paths[:2]:
                        for right in paths[2:]:
                            if left.bounds[2] >= right.bounds[0]:
                                hit = pathops.op(left, right, pathops.PathOp.INTERSECTION)
                                assert abs(hit.area) < 0.5, (file, w, text, kern)


def test_additional_marks_and_signs():
    for file in binaries():
        tt, font, _ = load(file)
        for w in weights(tt):
            font.set_variations({"wght": w})
            for mark in "̤̍̑᷄᷅᷆͟":
                above = unicodedata.combining(mark) in (230, 234)
                for letter in "aeIi":
                    run = positioned(font, letter + mark)
                    assert len(run) == 2 and run[1][1] == 0
                    base, accent = outlines(font, run)
                    assert abs(accent.area) > 1000
                    if above:
                        assert accent.bounds[1] > base.bounds[3], (letter, mark, file, w)
                    else:
                        assert accent.bounds[3] < base.bounds[1], (letter, mark, file, w)
            signs = positioned(font, "‟‧⁊⸗")
            assert len(set(g for g, *_ in signs)) == 4
            for (_, advance, *_), q in zip(signs, outlines(font, signs)):
                assert advance > 0 and abs(q.area) > 1000


def test_azerbaijani_contrasts():
    sample = next(
        text for language, text in dict(corpus()[0])["Letters and translation"] if language == "az"
    )
    assert set("İiıƏəŞşğüçö") <= set(sample)
    for file in binaries():
        tt, font, _ = load(file)
        for w in weights(tt, step=1):
            font.set_variations({"wght": w})
            original = positioned(font, sample, "az")
            assert original == positioned(font, unicodedata.normalize("NFD", sample), "az"), (
                file,
                w,
            )
            glyphs = positioned(font, "ƏəEeİiIıŞş", "az")
            assert len({g[0] for g in glyphs}) == 10, (file, w)
            for dotted, plain in [("İ", "I"), ("i", "ı")]:
                a, b = [next(outlines(font, positioned(font, c, "az"))) for c in (dotted, plain)]
                assert (
                    len(list(a.contours)) == len(list(b.contours)) + 1 and a.bounds[3] > b.bounds[3]
                ), (
                    file,
                    w,
                    dotted,
                )
