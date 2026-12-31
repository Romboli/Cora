"""Render the family page and Google Fonts article from the same editorial text.

Run make docs after building. Release staging regenerates these files before validation.
"""

import sys
from html import escape
from pathlib import Path

from corpus import base_inventories
from fontTools.ttLib import TTFont
from metadata import CSS, DEFAULT, DOCS, FAMILY, KEY, NAME, PS, STYLES, config, distribution
from outputs import write_files

PAGE = DOCS / "README.md"
ARTICLE = DOCS / "ARTICLE.en_us.html"
GENERATED = (PAGE, ARTICLE, DOCS / "Specimen.png")
NOTES = "<!-- Family notes -->"


def coverage(rows, reviews):
    gaps = {row[0]: row for row in rows if row[9]}
    if gaps.keys() != reviews.keys():
        raise ValueError(f"Review changed auxiliary inventory: {gaps.keys() ^ reviews.keys()}")
    lines = [
        "## Language evidence",
        "",
        f"{len(rows)} Latin-script inventories include every base character. "
        f"{sum(bool(row[5]) for row in rows)} also have usable reference texts. "
        "These counts include variants. Editorial suitability requires native review.",
    ]
    if gaps:
        lines.extend(
            [
                "",
                "### Auxiliary characters to review",
                "",
                "| Language | Outside the font | Design consideration |",
                "| --- | --- | --- |",
            ]
        )
        for key, row in gaps.items():
            chars = " ".join(chr(int(code[2:], 16)) for code in row[9].split())
            lines.append(f"| {row[1]} | {chars} | {reviews[key]} |")
    return "\n".join(lines)


def render():
    if KEY != DEFAULT:
        raise ValueError("Documentation requires the default release profile")
    distribution(Path("fonts"))
    source = PAGE.read_text()
    if source.count(NOTES) != 1:
        raise ValueError("Expected exactly one family notes boundary")
    notes = source.partition(NOTES)[2].strip()
    paragraphs = [p.format(name=NAME) for p in config["editorial"]["paragraphs"]]
    inventory = base_inventories()
    evidence = coverage(inventory, config.get("auxiliary_review", {}))
    with TTFont(f"fonts/variable/{PS}[wght].ttf") as font:
        features = sorted(
            {
                r.FeatureTag
                for table in ("GSUB", "GPOS")
                for r in font[table].table.FeatureList.FeatureRecord
            }
        )
        glyphs = len(font.getGlyphOrder())
        encoded = len(font.getBestCmap())
    description = "\n\n".join(paragraphs)
    styles = " · ".join(f"{label} ({w})" for w, label in sorted(STYLES.items()))
    alt = f"{NAME} in {len(STYLES)} weights with a Portuguese reading sample"
    page = f"""<!-- Generated above the family notes boundary. Run make docs to refresh. -->
# {NAME}

![{alt}](Specimen.png)

{description}

## Specifications

**Upright and italic** · {styles}

**Repertoire** · {glyphs} glyphs · {encoded} Unicode code points

**OpenType** · {" ".join(f"`{tag}`" for tag in features)}

## Use

Install the [variable fonts](../../fonts/variable) or the individual desktop styles from the [release]({FAMILY["repository"]}/releases). Installing both can duplicate styles.

For the web, keep `{CSS}` beside the variable WOFF2 files and use `font-family: "{NAME}", sans-serif`.

{evidence}

{NOTES}

{notes}
"""
    article = "\n".join(f"<p>{escape(p)}</p>" for p in paragraphs)
    article += f"""
<img src="Specimen.png" alt="{escape(alt)}" />

<p>Development and sources are tracked in the <a href="{escape(FAMILY["repository"])}">{escape(FAMILY["manufacturer"])} project repository</a>.</p>
"""
    return {PAGE: page.encode(), ARTICLE: article.encode()}


if __name__ == "__main__":
    generated = render()
    if sys.argv[1:] == ["--check"]:
        if any(path.read_bytes() != expected for path, expected in generated.items()):
            sys.exit("Stale family documentation. Run make docs.")
    else:
        write_files(generated)
