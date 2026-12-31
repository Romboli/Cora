"""Embed the family in offline HTML from make proof and make quality.

The proof also supplies an indexed copy for its glyph viewer. Third-party
reports keep their findings and layout, with typography applied last.
"""

from base64 import b64encode
from pathlib import Path

from metadata import PS, STYLES


def face(alias, style, raw):
    encoded = b64encode(raw).decode()
    return (
        f"@font-face{{font-family:{alias};font-style:{style};"
        f"font-weight:{min(STYLES)} {max(STYLES)};"
        f"src:url(data:font/woff2;base64,{encoded}) format('woff2')}}"
    )


def typography():
    css = ""
    for style, suffix in (("normal", ""), ("italic", "-Italic")):
        file = Path(f"fonts/webfonts/{PS}{suffix}[wght].woff2")
        css += face("Proof", style, file.read_bytes())
    return (
        css
        + """
    html, body, body *, body *::before, body *::after, ::placeholder {
      font-family: Proof !important;
      font-synthesis: none;
    }
    body .glyph div {font-family: Index !important}
    body {font-weight:400}
    """
    )


def apply_typography(path):
    html = path.read_text()
    if "</head>" not in html:
        raise ValueError(f"Missing report head in {path}")
    path.write_text(html.replace("</head>", "<style>" + typography() + "</style></head>", 1))
