"""Shape the shared multilingual corpus without fallback.

Run via make test. The offline proof uses corpus() for the same material.
"""

import csv
import io
import json
import re
import unicodedata as u
from pathlib import Path

import gflanguages as gf
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from metadata import PS, STYLES


def clean(s):
    return u.normalize("NFC", " ".join(s.split()))


def language_tag(lang):
    # GF puts variants before the script in IDs such as tw_akuapem_Latn.
    language, *parts = lang.id.replace("_", "-").split("-")
    return "-".join(
        [language, lang.script, *sorted((p for p in parts if p != lang.script), key=len)]
    )


def corpus():
    chars = set(map(chr, TTFont(f"fonts/ttf/{PS}-Regular.ttf").getBestCmap()))
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    for line in Path("tests/data/reading.txt").read_text().splitlines():
        if line.startswith("# "):
            sections.append((line[2:], []))
        elif line:
            language = "pt-BR"
            if match := re.match(r"^\[([a-z]{2,3})\] (.*)", line):
                language, line = match.groups()
            sections[-1][1].append((language, line))
    records = []
    inventory = []
    for lang in sorted(gf.LoadLanguages().values(), key=lambda entry: entry.name):
        if lang.script != "Latn":
            continue
        base = gf.parse(lang.exemplar_chars.base)
        texts = list(
            dict.fromkeys(
                clean(getattr(lang.sample_text, k.name))
                for k in lang.sample_text.DESCRIPTOR.fields
                if k.name != "note"
            )
        )
        samples = [x for x in texts if x]
        letters = set("".join(samples))

        def gaps(field):
            missing = gf.parse(getattr(lang.exemplar_chars, field)) - chars
            return " ".join(f"U+{ord(c):04X}" for c in sorted(missing))

        mark_codes = gaps("marks")
        auxiliary = gaps("auxiliary")
        gap = (base | letters) - chars
        available = [x for x in samples if set(x) <= chars]
        alphabet = " ".join(t.strip("{}") for t in lang.exemplar_chars.base.split())
        kind = "Outside coverage"
        if base and base <= chars:
            kind = "Inventory and text" if available else "Inventory only"
        elif available:
            kind = "Partial sample" if base else "Text only"
        if available or (base and base <= chars):
            records.append(
                [
                    lang.name,
                    language_tag(lang),
                    kind,
                    alphabet if base <= chars else "",
                    sorted(available, key=len, reverse=True),
                    mark_codes,
                    auxiliary,
                ]
            )
        inventory.append(
            [
                lang.id,
                lang.name,
                kind,
                len(base),
                len(base - chars),
                len(available),
                len(samples),
                " ".join(f"U+{ord(c):04X}" for c in sorted(gap)),
                mark_codes,
                auxiliary,
                gaps("punctuation"),
                gaps("numerals"),
            ]
        )
    display = [
        "◌" + c if u.combining(c) else c
        for c in sorted(chars)
        if not u.category(c).startswith(("Z", "C"))
    ]
    sections.append(
        (
            "Visible repertoire",
            [("pt-BR", " ".join(display[i : i + 36])) for i in range(0, len(display), 36)],
        )
    )
    sections.append(("Context", json.loads(Path("tests/data/samples.json").read_text())))
    return sections, records, inventory


def base_inventories():
    return [row for row in corpus()[2] if row[2].startswith("Inventory")]


def language_csv(inventory):
    f = io.StringIO()
    out = csv.writer(f)
    out.writerow(
        [
            "ID",
            "Language",
            "Evidence",
            "Base",
            "Missing",
            "Usable samples",
            "Total samples",
            "Base or text gaps",
            "Missing exemplar marks",
            "Missing auxiliary",
            "Missing punctuation",
            "Missing numerals",
        ]
    )
    out.writerows(inventory)
    return f.getvalue().encode("utf-8-sig")


def run():
    sections, records, _ = corpus()
    runs = [pair for _, paragraphs in sections for pair in paragraphs]
    for _, code, _, abc, samples, *_ in records:
        runs.extend((code, s) for s in [abc, *samples] if s)
    count = 0
    total = 0
    for p in sorted(Path("fonts").glob("*/*")):
        if p.suffix not in (".ttf", ".woff2"):
            continue
        t = TTFont(p)
        t.flavor = None
        raw = io.BytesIO()
        t.save(raw)
        font = hb.Font(hb.Face(raw.getvalue()))
        for w in STYLES if "fvar" in t else [t["OS/2"].usWeightClass]:
            font.set_variations({"wght": w})
            for code, s in runs:
                buf = hb.Buffer()
                buf.add_str(s)
                buf.guess_segment_properties()
                buf.language = code
                hb.shape(font, buf)
                if 0 in [a.codepoint for a in buf.glyph_infos]:
                    raise ValueError(
                        (
                            p,
                            w,
                            code,
                            s[:100],
                            [hex(ord(s[a.cluster])) for a in buf.glyph_infos if not a.codepoint],
                        )
                    )
                total += len(buf.glyph_infos)
            count += 1
    from collections import Counter

    print(Counter(a[2] for a in records), len(records), len(runs), count, total)


if __name__ == "__main__":
    run()
