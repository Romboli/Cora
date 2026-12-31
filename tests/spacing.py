"""Screen ordered character pairs for unsafe horizontal spacing.

Run python tests/spacing.py fonts Build/work/spacing.json in release QA.
"""

import json
import sys
import unicodedata as ud
from ctypes import string_at
from pathlib import Path

import freetype as ft
import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from font_support import weights as weight_grid
from metadata import STYLES


def positioned_pairs(tt, names):
    """Always shape GPOS pairs, even when their unkerned outlines are far apart."""
    mask = np.zeros((len(names), len(names)), dtype=bool)
    indices: dict[str, list[int]] = {}
    for i, name in enumerate(names):
        indices.setdefault(name, []).append(i)
    for lookup in tt["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            kind = lookup.LookupType
            if kind == 9:
                kind, sub = sub.ExtensionLookupType, sub.ExtSubTable
            if kind != 2:
                continue
            for i, name in enumerate(sub.Coverage.glyphs):
                for a in indices.get(name, ()):
                    if sub.Format == 2:
                        mask[a, :] = True
                    else:
                        for rec in sub.PairSet[i].PairValueRecord:
                            mask[a, indices.get(rec.SecondGlyph, [])] = True
    return mask


def audit(path, weights):
    face = ft.Face(str(path))
    face.set_pixel_sizes(0, 250)
    font = hb.Font(hb.Face(path.read_bytes()))
    tt = TTFont(path)
    cmap = tt.getBestCmap()
    chars = [chr(c) for c in sorted(cmap) if not ud.category(chr(c)).startswith(("Z", "M", "C"))]
    names = [cmap[ord(c)] for c in chars]
    languages = [""] * len(chars)
    # Single-character locl substitutions. Catalan middle dots require a triplet.
    for lang, text in (("wo", "Ŋ"), ("ro", "ŞşŢţ")):
        for ch in text:
            buf = hb.Buffer()
            buf.add_str(ch)
            buf.guess_segment_properties()
            buf.language = lang
            hb.shape(font, buf)
            names.append(tt.getGlyphName(buf.glyph_infos[0].codepoint))
            languages.append(lang)
            chars.append(ch)
    n = len(chars)
    gids = [tt.getGlyphID(name) for name in names]
    adjusted = positioned_pairs(tt, names)
    for weight in weights:
        if "fvar" in tt:
            face.set_var_design_coords([weight])
            font.set_variations({"wght": weight})
        left = np.full((n, 400), 4000, dtype=np.int16)
        right = left.copy()
        for i, gid in enumerate(gids):
            face.load_glyph(gid, ft.FT_LOAD_NO_HINTING | ft.FT_LOAD_RENDER)
            g = face.glyph
            b = g.bitmap
            pixels = (
                np.frombuffer(string_at(b._FT_Bitmap.buffer, b.rows * b.pitch), np.uint8).reshape(
                    b.rows, b.pitch
                )
                > 95
            )
            idx = np.where(pixels.any(axis=1))[0]
            if len(idx) == 0:
                raise ValueError(names[i])
            rows = 280 - g.bitmap_top + idx
            if rows[0] <= 0 or rows[-1] >= left.shape[1] - 1:
                raise ValueError((path, weight, names[i], "outside spacing grid"))
            left[i, rows] = (pixels.argmax(axis=1)[idx] + g.bitmap_left) * 4
            right[i, rows] = (
                round(g.advance.x / 16)
                - (g.bitmap_left + b.width - pixels[:, ::-1].argmax(axis=1)[idx]) * 4
            )
        # Include near misses on neighbouring scanlines.
        left = np.minimum(left, np.minimum(np.roll(left, 1, axis=1), np.roll(left, -1, axis=1)) + 2)
        gaps = np.full((n, n), 4000, dtype=np.int16)
        for j in range(400):
            if right[:, j].min() + int(left[:, j].min()) < 110:
                np.minimum(gaps, right[:, j, None] + left[None, :, j], out=gaps)
        results: dict[str, int] = {}
        for a, b in zip(*np.where((gaps < 110) | adjusted)):
            pair = chars[a] + chars[b]
            # Positive kerning can conceal a collision in the unadjusted pair.
            for kern in (True, False) if gaps[a, b] < 30 else (True,):
                buf = hb.Buffer()
                buf.add_str(pair)
                buf.guess_segment_properties()
                lang = languages[a] or languages[b]
                buf.language = lang or "und"
                hb.shape(font, buf, {"liga": False, "kern": kern})
                infos = buf.glyph_infos
                if len(infos) != 2 or (infos[0].codepoint, infos[1].codepoint) != (
                    gids[a],
                    gids[b],
                ):
                    continue
                pos = buf.glyph_positions
                k = (
                    pos[0].x_advance
                    - font.get_glyph_h_advance(infos[0].codepoint)
                    + pos[1].x_offset
                    - pos[0].x_offset
                )
                # FreeType scanlines run downwards, four font units per pixel.
                dy = round((pos[1].y_offset + pos[0].y_advance - pos[0].y_offset) / 4)
                if abs(dy) >= left.shape[1]:
                    continue
                if dy:
                    gap = (
                        int(
                            (
                                right[a, max(0, -dy) : 400 - max(0, dy)]
                                + left[b, max(0, dy) : 400 - max(0, -dy)]
                            ).min()
                        )
                        + k
                    )
                else:
                    gap = int(gaps[a, b] if gaps[a, b] < 110 else (right[a] + left[b]).min()) + k
                if gap < 30:
                    key = f"{lang}:{pair}" if lang else pair
                    if kern or gap < results.get(key, 30):
                        results[key if kern else "kern-off:" + key] = gap
        print(
            path.stem,
            weight,
            n,
            len(results),
            sorted(results.items(), key=lambda x: x[1])[:4],
            flush=True,
        )
        yield (path.stem + " " + str(weight)), results


if __name__ == "__main__":
    root = Path(sys.argv[1])
    records = {}
    for path in sorted(root.glob("variable/*.ttf")) + sorted(root.glob("ttf/*.ttf")):
        weights = weight_grid(TTFont(path))
        for k, v in audit(path, weights):
            records[k] = v
    Path(sys.argv[2]).write_text(json.dumps(records, ensure_ascii=False))
    tight = [
        (key, pair, v) for key, values in records.items() for pair, v in values.items() if v < 12
    ]
    expected = 2 * (len(STYLES) + len(range(min(STYLES), max(STYLES) + 1, 25)))
    if len(records) != expected or tight:
        raise SystemExit(f"{len(records)} runs, {len(tight)} pairs below 12 units: {tight[:20]}")
