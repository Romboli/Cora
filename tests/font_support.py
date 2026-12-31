"""Shared shaping and geometry utilities for pytest.

Imported by the binary and typography checks. Run with make test.
"""

import io
from functools import lru_cache
from pathlib import Path

import pathops
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from metadata import STYLES


def binaries():
    files = sorted(p for p in Path("fonts").glob("*/*") if p.suffix in {".ttf", ".woff2"})
    assert len(files) == 4 * (1 + len(STYLES)), files
    return files


def weights(tt, step=25):
    if "fvar" in tt:
        axis = next(a for a in tt["fvar"].axes if a.axisTag == "wght")
        return range(int(axis.minValue), int(axis.maxValue) + 1, step)
    return [tt["OS/2"].usWeightClass]


@lru_cache(maxsize=64)
def _sfnt(path):
    if path.suffix == ".ttf":
        return path.read_bytes()
    tt = TTFont(path)
    tt.flavor = None
    raw = io.BytesIO()
    tt.save(raw)
    return raw.getvalue()


def load(path):
    # Share immutable bytes across tests, never mutable variation or shaping state.
    raw = _sfnt(path)
    return TTFont(io.BytesIO(raw)), hb.Font(hb.Face(raw)), raw


def positioned(font, text, lang=None, **features):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    if lang:
        buf.language = lang
    hb.shape(font, buf, features)
    assert all(g.codepoint for g in buf.glyph_infos), (lang, text)
    return [
        (g.codepoint, p.x_advance, p.x_offset, p.y_offset)
        for g, p in zip(buf.glyph_infos, buf.glyph_positions, strict=True)
    ]


def named(tt, font, text, lang=None, **features):
    return [
        (tt.getGlyphName(g), advance, dx, dy)
        for g, advance, dx, dy in positioned(font, text, lang, **features)
    ]


def outlines(font, run, slant=0):
    x = 0
    for gid, advance, dx, dy in run:
        q = pathops.Path()
        font.draw_glyph_with_pen(gid, q.getPen())
        yield q.transform(1, 0, -slant, 1, x + dx - slant * dy, dy)
        x += advance


def upright(tt, font, text, **features):
    slant = 0.165 if tt["post"].italicAngle else 0
    run = positioned(font, text, **features)
    return [
        (tt.getGlyphName(gid), path)
        for (gid, *_), path in zip(run, outlines(font, run, slant), strict=True)
    ]


def contours(shape, text):
    return sorted([c for _, q in shape(text) for c in q.contours], key=lambda c: c.bounds[1])


def center(q):
    left, _, right, _ = q.bounds
    return (left + right) / 2
