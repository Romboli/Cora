"""Check bowl extrema, cut terminals and central master joins.

Part of the font QA suite. Run python -m pytest tests/test_master_geometry.py.
"""

from math import atan2, degrees

from metadata import ROOT
from ufoLib2 import Font


def tangent_angle(points, index):
    a, node, b = points[index - 1], points[index], points[(index + 1) % len(points)]
    dx, dy = node.x - a.x, node.y - a.y
    ex, ey = b.x - node.x, b.y - node.y
    return abs(degrees(atan2(dx * ey - dy * ex, dx * ex + dy * ey)))


def test_master_geometry():
    masters = sorted(ROOT.glob("*.ufo"))
    assert len(masters) == 8
    for p in masters:
        ufo = Font.open(p)
        for c in "bdhpq":
            ys = [q.y for contour in ufo[c] for q in contour.points]
            assert min(abs(y - 509) for y in ys) < 0.1, (p, c)
            if c != "h":
                assert min(abs(y + 11) for y in ys) < 0.1, (p, c)
        for c, h in [("x", 498), ("k", 498), ("K", 672)]:
            points = ufo[c].contours[0].points
            for y in [0, h]:
                minimum = 2 if c == "k" and y == 498 else 4
                assert sum(abs(q.y - y) < 0.01 for q in points) >= minimum, (p, c, y)
        for c in "as":
            selected = 0
            for contour in ufo[c]:
                pts = contour.points
                for i, m in enumerate(pts):
                    if not m.type or not 185 < m.y < 325 or not 205 < m.x < 345:
                        continue
                    angle = tangent_angle(pts, i)
                    assert angle < 3, (p, c, m, angle)
                    selected += 1
            assert selected >= 2, (p, c, selected)
    print("Bowl extrema, cut terminals and central joins passed in eight masters")


def test_hryvnia_tangents():
    for p in ROOT.glob("*.ufo"):
        contour = Font.open(p)["uni20B4"].contours[0]
        pts = contour.points
        for i, node in enumerate(pts):
            if not node.smooth:
                continue
            angle = tangent_angle(pts, i)
            assert angle < 2, (p, i, angle)
