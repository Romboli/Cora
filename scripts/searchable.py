"""Export searchable single-page PDF fixtures with per-cluster Unicode maps.

Used by tests/documents.py during make release. Call export() with a TTF, lines and path.
"""

import zlib
from io import BytesIO

import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont


def stream(data, extra=""):
    data = zlib.compress(data)
    return (
        f"<< /Filter /FlateDecode /Length {len(data)} {extra} >>\nstream\n".encode()
        + data
        + b"\nendstream"
    )


def export(source, lines, target, weight=400):
    tt = TTFont(source)
    font = hb.Font(hb.Face(source.read_bytes()))
    font.set_variations({"wght": weight})
    glyphs = {".notdef": TTGlyphPen(None).glyph()}
    widths = {".notdef": (500, 0)}
    texts = {}
    codes = {}
    content = []
    for i, line in enumerate(lines):
        b = hb.Buffer()
        b.add_str(line)
        b.guess_segment_properties()
        if b.direction != "ltr":
            raise ValueError("This proof supports left-to-right lines only")
        hb.shape(font, b)
        clusters: dict[int, list[tuple[int, int, int, int]]] = {}
        for g, p in zip(b.glyph_infos, b.glyph_positions):
            if not g.codepoint:
                raise ValueError(line)
            clusters.setdefault(g.cluster, []).append(
                (g.codepoint, p.x_advance, p.x_offset, p.y_offset)
            )
        ids = []
        length = 0
        for start, end in zip(clusters, list(clusters)[1:] + [len(line)]):
            text = line[start:end]
            run = clusters[start]
            key = (text, tuple(run))
            length += sum(r[1] for r in run)
            if key not in codes:
                cid = len(glyphs)
                codes[key] = cid
                name = f"c{cid}"
                pen = TTGlyphPen(None)
                x = 0
                for gid, adv, dx, dy in run:
                    font.draw_glyph_with_pen(gid, TransformPen(pen, (1, 0, 0, 1, x + dx, dy)))
                    x += adv
                glyph = pen.glyph()
                glyph.recalcBounds(None)
                glyphs[name] = glyph
                widths[name] = (x, glyph.xMin)
                texts[cid] = text.encode("utf-16-be").hex()
            ids.append(f"{codes[key]:04X}")
        if length > 31000 or i >= 22 or len(glyphs) > 65535:
            raise ValueError("Proof exceeds page capacity")
        content.append(f"BT /C 16 Tf 48 {784 - i * 33} Td <{''.join(ids)}> Tj ET")
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap(
        {int(value, 16): f"c{cid}" for cid, value in texts.items() if len(value) == 4}
    )
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(widths)
    fb.setupHorizontalHeader(ascent=928, descent=-422)
    fb.font["name"] = tt["name"]
    fb.setupOS2(
        sTypoAscender=928,
        sTypoDescender=-422,
        usWinAscent=958,
        usWinDescent=369,
        usWeightClass=weight,
    )
    fb.setupPost()
    fb.font.recalcTimestamp = False
    fb.font["head"].created = fb.font["head"].modified = tt["head"].modified
    raw = BytesIO()
    fb.save(raw)
    cmap = [
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
        "/CMapName /CoraUnicode def /CMapType 2 def",
        "1 begincodespacerange <0000> <FFFF> endcodespacerange",
    ]
    items = [f"<{cid:04X}> <{value}>" for cid, value in texts.items()]
    for j in range(0, len(items), 100):
        group = items[j : j + 100]
        cmap.extend([f"{len(group)} beginbfchar", *group, "endbfchar"])
    cmap.append("endcmap CMapName currentdict /CMap defineresource pop end end")
    ps = "CORAPF+" + tt["name"].getDebugName(6)
    advances = " ".join(str(w) for w, _ in widths.values())
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /C 4 0 R >> >> /Contents 9 0 R >>",
        f"<< /Type /Font /Subtype /Type0 /BaseFont /{ps} /Encoding /Identity-H /DescendantFonts [5 0 R] /ToUnicode 8 0 R >>",
        f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{ps} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /CIDToGIDMap /Identity /FontDescriptor 6 0 R /W [0 [{advances}]] >>",
        f"<< /Type /FontDescriptor /FontName /{ps} /Flags 4 /FontBBox [-500 -422 2000 1100] /ItalicAngle {tt['post'].italicAngle} /Ascent 928 /Descent -422 /CapHeight 672 /StemV 85 /FontFile2 7 0 R >>",
        stream(raw.getvalue(), f"/Length1 {raw.tell()}"),
        stream("\n".join(cmap).encode()),
        stream("\n".join(content).encode()),
    ]
    pdf = bytearray(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(pdf))
        pdf.extend(
            f"{i} 0 obj\n".encode()
            + (obj.encode() if isinstance(obj, str) else obj)
            + b"\nendobj\n"
        )
    pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n".encode()
    )
    target.write_bytes(pdf)
