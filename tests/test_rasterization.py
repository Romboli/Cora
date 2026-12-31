"""Detect indistinguishable pairs and new FreeType monochrome collisions.

Part of the font QA suite. Run python -m pytest tests/test_rasterization.py.
"""

import os
from pathlib import Path

import freetype as ft
import pytest
from metadata import PS, STYLES
from PIL import Image


def faces():
    static = sorted(Path("fonts/ttf").glob("*.ttf"))
    variable = sorted(Path("fonts/variable").glob("*.ttf"))
    assert len(static) == 2 * len(STYLES) and len(variable) == 2
    for file in static:
        yield file.stem.removeprefix(PS + "-"), ft.Face(str(file))
    for file in variable:
        face = ft.Face(str(file))
        for weight in range(min(STYLES), max(STYLES) + 1, 25):
            face.set_var_design_coords([weight])
            yield f"{file.stem}@{weight}", face


pairs = ["åȧ", "ẘẇ", "ẙẏ", "ůu", "ĳĲ", "ỉi", "ĥȟ", "ĔĚ", "ăǎ", "ĭǐ", "ǗǛ"]


def render(face, char, scale):
    face.load_char(char, ft.FT_LOAD_RENDER)
    g = face.glyph
    b = g.bitmap
    image = Image.new("L", (32 * scale, 36 * scale), 0)
    image.paste(
        Image.frombytes("L", (b.width, b.rows), bytes(b.buffer)),
        (6 * scale + g.bitmap_left, 25 * scale - g.bitmap_top),
    )
    return image


@pytest.mark.parametrize("scale", [1, 4])
def test_distinct_pairs(scale):
    total = 0
    collisions = []
    for name, face in faces():
        total += 1
        for size in range(10, 21):
            face.set_pixel_sizes(0, size * scale)
            for pair in pairs:
                a, b = [render(face, c, scale) for c in pair]
                assert a.tobytes() != b.tobytes(), (name, size, pair)
                if (
                    a.point(lambda p: 255 if p >= 128 else 0).tobytes()
                    == b.point(lambda p: 255 if p >= 128 else 0).tobytes()
                ):
                    collisions.append((name, size, pair))
    print(
        scale,
        "x grayscale OK. Threshold collisions at 50%:",
        len(collisions),
        "of",
        total * 11 * len(pairs),
    )
    require_grid()
    # Improvements cannot offset new threshold collisions.
    known = set(Path("tests/data/monochrome.txt").read_text().splitlines()) if scale == 1 else set()
    unexpected = {f"{name} {size} {pair}" for name, size, pair in collisions} - known
    assert not unexpected, sorted(unexpected)


def require_grid():
    if ft.version() != (2, 12, 0):
        message = f"Raster baselines require FreeType 2.12.0, found {ft.version()}"
        if os.getenv("CI") or os.getenv("CORA_REVISION"):
            pytest.fail(message)
        pytest.skip(message)


def test_j_grid_and_stacked_accents():
    # Adjacent integer positions can round in opposite directions on the same grid.
    for file in Path("fonts").glob("*/*.ttf"):
        face = ft.Face(str(file))
        for w in range(min(STYLES), max(STYLES) + 1) if face.has_multiple_masters else [None]:
            if w:
                face.set_var_design_coords([w])
            for size in range(6, 65):
                face.set_pixel_sizes(0, size)
                face.load_char("ȷ", ft.FT_LOAD_DEFAULT)
                body = face.glyph.outline.points
                advance = face.glyph.advance.x
                face.load_char("j", ft.FT_LOAD_DEFAULT)
                outline = face.glyph.outline
                assert len(outline.contours) == 2 and face.glyph.advance.x == advance, (
                    file,
                    w,
                    size,
                )
                split = outline.contours[0] + 1
                points = outline.points
                assert body in (points[:split], points[split:]), (file, w, size)
                if 8 <= size <= 13:
                    for pair in ["ṐṒ", "ḔḖ", "ḕḗ", "ṑṓ", "ṤṦ"]:
                        a, b = pair[0], pair[1]
                        assert render(face, a, 1).tobytes() != render(face, b, 1).tobytes(), (
                            file,
                            w,
                            size,
                            a,
                            b,
                        )


def test_thresholded_marks():
    require_grid()
    cases = {
        "Regular": [(16, "ÀÁ"), (16, "ÈÉ")],
        "ExtraBold": [(18, "àá")],
        "MediumItalic": [(16, "ªº"), (18, "iì")],
        "Light": [(18, "UƯ")],
        "Bold": [(24, "ỂẾ")],
        f"{PS}[wght]@300": [(17, "aā")],
    }
    checked = set()
    for name, face in faces():
        if name not in cases:
            continue
        checked.add(name)
        for size, pair in cases[name]:
            face.set_pixel_sizes(0, size)
            masks = {
                render(face, c, 1).point(lambda p: 255 if p >= 128 else 0).tobytes() for c in pair
            }
            assert len(masks) == 2, (name, size, pair)
    assert checked == cases.keys()


def identity_sheet():
    """Return the named styles at reading and display sizes for optical review."""
    require_grid()
    chars = "aglĳijȷ0Ooßẞæœãẽçǰ:;?!"
    files = sorted(Path("fonts/ttf").glob("*.ttf"))
    sheet = Image.new("L", (64 * len(chars), 108 * len(files)))
    for row, file in enumerate(files):
        face = ft.Face(str(file))
        for scale, offset in ((1, 0), (2, 36)):
            face.set_pixel_sizes(0, 18 * scale)
            for col, char in enumerate(chars):
                cell = render(face, char, scale)
                box = cell.getbbox()
                assert box and min(box[:2]) > 0 and box[2] < cell.width and box[3] < cell.height, (
                    file,
                    char,
                    scale,
                )
                sheet.paste(cell, (64 * col, row * 108 + offset))
    return sheet, files, chars


def test_identity():
    from PIL import ImageChops

    actual, files, chars = identity_sheet()
    with Image.open("tests/data/identity.png") as expected:
        assert expected.size == actual.size
        diff = ImageChops.difference(expected, actual)
    changes = []
    for row, file in enumerate(files):
        for col, char in enumerate(chars):
            x, y = col * 64, row * 108
            if diff.crop((x, y, x + 64, y + 108)).getbbox():
                changes.append((file.name, char))
    assert not changes, changes


def test_bete_bendi_tone():
    require_grid()
    from font_support import load, positioned

    file = Path(f"fonts/ttf/{PS}-Italic.ttf")
    _, font, _ = load(file)
    face = ft.Face(str(file))
    face.set_pixel_sizes(0, 24)

    def threshold(text):
        image = Image.new("L", (64, 64))
        x = 0
        for gid, advance, dx, dy in positioned(font, text, "btt"):
            face.load_glyph(gid, ft.FT_LOAD_RENDER)
            glyph = face.glyph
            bm = glyph.bitmap
            mask = Image.frombytes("L", (bm.width, bm.rows), bytes(bm.buffer))
            left = 16 + round((x + dx) * 24 / 1000) + glyph.bitmap_left
            top = 40 - round(dy * 24 / 1000) - glyph.bitmap_top
            image.paste(255, (left, top, left + bm.width, top + bm.rows), mask)
            x += advance
        binary = image.point(lambda p: 255 if p >= 128 else 0)
        assert binary.getbbox()
        return binary.crop(binary.getbbox()).tobytes()

    assert threshold("ì") != threshold("i᷆")
