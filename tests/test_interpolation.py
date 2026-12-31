"""Verify bounds and advance continuity at every integer weight.

Part of the font QA suite. Run python -m pytest tests/test_interpolation.py.
"""

from font_support import weights
from pathlib import Path

import pathops
import pytest
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from io import BytesIO
import uharfbuzz as hb
from fontTools.ttLib import TTFont


def test_interpolation():
    count = 0
    for path in sorted(Path("fonts/variable").glob("*.ttf")):
        t = TTFont(path)
        f = hb.Font(hb.Face(path.read_bytes()))
        grid = weights(t, 1)
        check_steps(path, t, f, grid)
        count += len(grid) * len(t.getGlyphOrder())
    print(count, "integer weight glyph extent and advance checks")


def check_steps(path, t, f, grid):
    prev: list[tuple[int, ...]] = []
    areas: dict[int, float] = {}
    for w in grid:
        f.set_variations({"wght": w})
        row = []
        for i, g in enumerate(t.getGlyphOrder()):
            e = f.get_glyph_extents(i)
            a = f.get_glyph_h_advance(i)
            assert a >= 0, (path, w, g, a)
            if t["glyf"][g].numberOfContours:
                assert e and e.width > 0 and e.height < 0, (path, w, g, e)
                assert (
                    e.y_bearing <= t["OS/2"].usWinAscent + 1
                    and e.y_bearing + e.height >= -t["OS/2"].usWinDescent - 1
                ), (path, w, g, e)
                # Bounds miss disappearing counters. Adjacent areas in 1.121 vary by <0.4%.
                ink = pathops.Path()
                f.draw_glyph_with_pen(i, ink.getPen())
                area = ink.area
                previous = areas.get(i, area)
                assert area > 0 and abs(area - previous) <= 0.01 * max(previous, area), (
                    path,
                    w,
                    g,
                    "ink area",
                    previous,
                    area,
                )
                areas[i] = area
                metrics: tuple[int, ...] = (
                    a,
                    e.x_bearing,
                    e.x_bearing + e.width,
                    e.y_bearing,
                    e.y_bearing + e.height,
                )
            else:
                assert not e or not (e.width or e.height), (path, w, g, e)
                metrics = (a,)
            if prev:
                # One unit of rounding at either endpoint plus a design step.
                assert all(abs(x - y) <= 3 for x, y in zip(prev[i], metrics, strict=True)), (
                    path,
                    w,
                    g,
                    prev[i],
                    metrics,
                )
            row.append(metrics)

        prev = row


def test_counter_collapse():
    # Close the counter for exactly one weight while retaining the outside bounds.
    path = next(p for p in Path("fonts/variable").glob("*.ttf") if "Italic" not in p.stem)
    t = TTFont(path)
    f = hb.Font(hb.Face(path.read_bytes()))
    grid = range(450, 453)
    check_steps(path, t, f, grid)
    support = []
    for weight in grid:
        f.set_variations({"wght": weight})
        support.append(f.get_var_coords_normalized()[0])
    glyph = t["glyf"]["O"]
    start = glyph.endPtsOfContours[0] + 1
    inner = glyph.coordinates[start:]
    x, y = (round(sum(axis) / len(inner)) for axis in zip(*inner))
    deltas = [(0, 0)] * start + [(x - i, y - j) for i, j in inner] + [(0, 0)] * 4
    t["gvar"].variations["O"].append(TupleVariation({"wght": tuple(support)}, deltas))
    raw = BytesIO()
    t.save(raw)
    with pytest.raises(AssertionError, match="451, 'O', 'ink area'"):
        check_steps(path, t, hb.Font(hb.Face(raw.getvalue())), grid)
