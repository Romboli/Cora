"""Calculate optical weight calibration and overlap flags for variable fonts.

Called by scripts/build.py during make build. Cache only derived geometry.
"""

import hashlib
import json
import os
import subprocess
import shutil
from itertools import pairwise
from pathlib import Path

from fontTools.pens.areaPen import AreaPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import OVERLAP_COMPOUND, flagOverlapSimple
from fontTools.varLib.models import normalizeValue

TEXT = "O Brasil recebe instituições e empresas para uma nova geração. Leitura de qualidade R$ 1.237,80. Hamburguesa, tipografia, 0123456789."


def weight_axis(font):
    (axis,) = font["fvar"].axes
    limits = (axis.minValue, axis.defaultValue, axis.maxValue)
    anchors = sorted(instance.coordinates["wght"] for instance in font["fvar"].instances)
    if (
        axis.axisTag != "wght"
        or len(set(anchors)) != len(anchors)
        or not set(limits) <= set(anchors)
        or anchors[0] != limits[0]
        or anchors[-1] != limits[-1]
    ):
        raise ValueError(f"Invalid named weights {anchors} for {limits}")
    return limits, anchors


def calibrate(font, report):
    cm = font.getBestCmap()

    def density(w):
        gs = font.getGlyphSet(location={"wght": w})
        pen = AreaPen(gs)
        advance = 0
        for ch in TEXT:
            g = gs[cm[ord(ch)]]
            g.draw(pen)
            advance += g.width
        return -pen.value / advance

    limits, anchors = weight_axis(font)

    def norm(x):
        return normalizeValue(x, limits)

    mapping = {norm(w): norm(w) for w in anchors}
    proof = []
    for left, right in pairwise(anchors):
        if right - left <= 2:
            continue
        w = (left + right) / 2
        value = density(w)
        target = (density(left) + density(right)) / 2
        low, high = left + 1, right - 1
        for _ in range(14):
            mid = (low + high) / 2
            if density(mid) < target:
                low = mid
            else:
                high = mid
        mapping[norm(w)] = norm(mid)
        proof.append(dict(weight=w, design=round(mid, 3), target=target, before=value))
    font["avar"] = newTable("avar")
    font["avar"].segments = {"wght": dict(sorted(mapping.items()))}
    for r in proof:
        r["after"] = density(r["weight"])
        assert abs(r["after"] - r["target"]) < abs(r["before"] - r["target"])
    report.write_text(json.dumps(proof, indent=2))


OVERLAP_SCHEMA = 1


def overlap_flags(font, kind, workspace):
    # Only import flags. Keep our own outlines, hinting, names and timestamps.
    raw = workspace / (kind + "-overlaps.ttf")
    font.recalcTimestamp = False
    font.save(raw)
    cli = shutil.which(os.getenv("FONTSPECTOR", "fontspector"))
    if not cli:
        raise FileNotFoundError("Fontspector is required to verify the overlap cache")
    # A rebuilt executable may retain the same path and reported version.
    with open(cli, "rb") as binary:
        tool = hashlib.file_digest(binary, "sha256").hexdigest()
    digest = hashlib.sha256(
        "\0".join(font.getGlyphOrder()).encode()
        + b"".join(font.getTableData(k) for k in ("glyf", "gvar", "avar", "fvar", "post"))
    ).hexdigest()
    manifest = Path("Build/work/" + kind + "-overlaps.json")
    data = json.loads(manifest.read_text()) if manifest.exists() else {}
    key = {"schema": OVERLAP_SCHEMA, "fontspector": tool, "sha256": digest}
    if any(data.get(k) != v for k, v in key.items()):
        args = [cli, "-c", "overlaps_bit", "--skip-network", "--succinct"]
        subprocess.run(args + ["--hotfix", str(raw)], check=True)
        fixed = TTFont(raw)
        data = {**key, "glyphs": []}
        for name in fixed.getGlyphOrder():
            g = fixed["glyf"][name]
            if not g.numberOfContours:
                continue
            if (
                g.components[0].flags & OVERLAP_COMPOUND
                if g.isComposite()
                else g.flags[0] & flagOverlapSimple
            ):
                data["glyphs"].append(name)
        (workspace / manifest.name).write_text(json.dumps(data, indent=2) + "\n")
    marked = set(data["glyphs"])
    for name in font.getGlyphOrder():
        g = font["glyf"][name]
        if g.isComposite():
            for c in g.components:
                c.flags &= ~OVERLAP_COMPOUND
            if name in marked:
                g.components[0].flags |= OVERLAP_COMPOUND
        elif g.numberOfContours:
            g.flags[0] &= ~flagOverlapSimple
            if name in marked:
                g.flags[0] |= flagOverlapSimple
