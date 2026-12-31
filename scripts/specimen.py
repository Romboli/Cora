"""Render the official marketing image for the Google Fonts article.

Run make specimen after building. CI checks the resulting image against Git.
"""

from pathlib import Path

from metadata import DEFAULT, DOCS, KEY, NAME, PS, STYLES
from outputs import confined
from PIL import Image, ImageDraw, ImageFont

if KEY != DEFAULT:
    raise ValueError("Specimen requires the default release profile")
confined(DOCS / "Specimen.png")
root = Path(__file__).resolve().parents[1]
im = Image.new("RGB", (1800, 1000), "#191725")
d = ImageDraw.Draw(im)


def line(x, y, text, style, size, color="#f9f6ef"):
    f = ImageFont.truetype(str(root / "fonts/ttf" / (PS + "-" + style + ".ttf")), size)
    assert x + d.textlength(text, font=f) < 1795
    d.text((x, y), text, fill=color, font=f, anchor="ls")


line(
    90,
    103,
    f"{NAME.split()[0].upper()}     /     TIPOGRAFIA                                      BRASIL                                     {min(STYLES)} – {max(STYLES)}",
    "Medium",
    32,
)
d.line((90, 151, 1705, 151), fill="#74717c", width=2)
line(71, 488, NAME.split(" ", 1)[0], "SemiBold", 268)
line(1190, 488, NAME.split(" ", 1)[-1], "Italic", 220, "#b7a7ff")
line(90, 665, "São Paulo, às três da manhã.", "Regular", 86)
line(90, 768, "A cidade ainda está acordada.", "Italic", 86)
d.line((90, 851, 1705, 851), fill="#74717c", width=2)
for i, t in enumerate(STYLES.values()):
    line(90 + 1620 * i // len(STYLES), 934, t, t, 42)
im.save(root / DOCS / "Specimen.png")
