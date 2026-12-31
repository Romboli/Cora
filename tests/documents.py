"""Check searchable PDF text and native cursor positions on macOS.

Run PYTHONPATH=scripts:. python tests/documents.py from the repository root with the project on PYTHONPATH.
"""

import subprocess
import zlib
from io import BytesIO
import sys
from pathlib import Path

import pathops
from fontTools.ttLib import TTFont

from searchable import export
from metadata import NAME, postscript_name, STYLES


def initial_outline(font):
    glyphs = font.getGlyphSet()
    outline = pathops.Path()
    glyphs[font.getBestCmap()[ord("R")]].draw(outline.getPen())
    return outline


def verify_embedded(pdf, weight, italic):
    # The searchable exporter writes the compressed FontFile2 stream first.
    raw = zlib.decompress(pdf.read_bytes().split(b"\nstream\n", 1)[1])
    reference = Path("fonts/ttf") / (postscript_name(weight, italic) + ".ttf")
    with TTFont(BytesIO(raw)) as subset, TTFont(reference) as static:
        assert subset["OS/2"].usWeightClass == weight, pdf
        actual, expected = initial_outline(subset), initial_outline(static)
        difference = pathops.op(actual, expected, pathops.PathOp.XOR).area / expected.area
        # Allow rounding of quadratic curves. The largest observed mismatch was 0.020%.
        assert difference < 0.001, (pdf, difference)


lines = Path("tests/searchable.txt").read_text().splitlines()
files = sorted(Path("fonts").glob("*/*.ttf"))
proofs = []
Path("Build/work/documents").mkdir(parents=True, exist_ok=True)
for f in files:
    for w in STYLES if "variable" in str(f) else [TTFont(f)["OS/2"].usWeightClass]:
        pdf = Path("Build/work/documents") / f"{f.stem}-{w}.pdf"
        export(f, lines, pdf, w)
        verify_embedded(pdf, w, "Italic" in f.stem)
        proofs.append(pdf)
assert len(proofs) == 4 * len(STYLES)
if sys.platform == "darwin":
    swift = ["swift", "-module-cache-path", "Build/work/swift-cache"]
    styles = [postscript_name(w, it) for w in STYLES for it in (False, True)]
    for group in ("variable", "ttf"):
        subprocess.run(
            [
                *swift,
                "tests/styles.swift",
                NAME,
                ",".join(styles),
                *sorted(Path("fonts", group).glob("*.ttf")),
            ],
            check=True,
        )
    subprocess.run(
        [
            *swift,
            "tests/documents.swift",
            ",".join(map(str, STYLES)),
            *files,
            *proofs,
        ],
        check=True,
    )
else:
    raise SystemExit("Full release verification requires macOS with CoreText and PDFKit.")
