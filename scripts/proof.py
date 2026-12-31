"""Generate an offline typography workbench from the current variable fonts.

Run make proof. Only the glyph inspector uses a private glyph-index mapping.
"""

import io
import json
import os
import subprocess
from presentation import face, typography
from importlib.metadata import distribution
from pathlib import Path

from corpus import corpus, language_csv
from outputs import write_files
from fontTools.ttLib import TTFont
from metadata import NAME, PS, STYLES, VERSION


def git(*args):
    if not Path(".git").exists():
        return ""
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def revision():
    return (git("rev-parse", "--short", "HEAD") or "Source archive") + (
        " · modified" if git("status", "--porcelain") else ""
    )


def render(data=None):
    sections, languages, _ = data if data is not None else corpus()
    css = [typography()]
    inventory: list[list[str]] = []
    for style, suffix in [("normal", ""), ("italic", "-Italic")]:
        src = Path(f"fonts/webfonts/{PS}{suffix}[wght].woff2")
        font = TTFont(src)
        codes: dict[str, list[str]] = {}
        for code, name in font.getBestCmap().items():
            codes.setdefault(name, []).append(f"U+{code:04X}")
        rows = [[name, " ".join(codes.get(name, []))] for name in font.getGlyphOrder()]
        if inventory and inventory != rows:
            raise ValueError("Glyph inventory mismatch")
        inventory = rows
        for table in font["cmap"].tables:
            if table.isUnicode() and table.format in (4, 12):
                table.cmap.update({0xE000 + i: n for i, (n, _) in enumerate(rows) if i})
        buf = io.BytesIO()
        font.recalcTimestamp = False
        font.save(buf)
        css.append(face("Index", style, buf.getvalue()))
    package = distribution("gflanguages")
    license_text = "\n".join(f.read_text() for f in (package.files or []) if "/licenses/" in str(f))
    assert "Apache License" in license_text
    data = dict(
        name=NAME,
        version=VERSION,
        styles=STYLES,
        sections=dict(sections),
        languages=languages,
        glyphs=inventory,
        license=Path("OFL.txt").read_text() + "\n\ngflanguages\n" + license_text,
        commit=os.getenv("CORA_REVISION") or revision(),
    )
    html = Path("scripts/proof.html").read_text().replace("/*FONTS*/", "".join(css))
    return html.replace("PROOF_DATA", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))


def generate():
    data = corpus()
    root = Path("Build/work")
    output = root / "proof/index.html"
    write_files({output: render(data).encode(), root / "Languages.csv": language_csv(data[2])})
    print(output)


if __name__ == "__main__":
    generate()
