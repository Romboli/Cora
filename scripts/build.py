"""Compile the authoritative UFOs into desktop and web fonts.

Run make build from the repository root. Also used by make release.
"""

import os
import shutil
import subprocess
from io import BytesIO
from pathlib import Path

import ttfautohint
from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont
from outputs import staging, install
from metadata import (
    ROOT,
    CSS,
    DEFAULT,
    KEY,
    postscript_name,
    style_label,
    web_css,
    distribution,
    FAMILY,
    NAME,
    PS,
    STYLES,
    VERSION,
    sync,
)

notice = Path("OFL.txt").read_text()
styles = STYLES


def polish(f, it, w=None):
    weight = w or 400
    style = styles[weight]
    label = style_label(weight, it)
    family = NAME
    legacy = family + (" " + style if weight not in (400, 700) else "")
    sub = ("Bold Italic" if it else "Bold") if weight == 700 else ("Italic" if it else "Regular")
    ps = postscript_name(weight, it)
    n = f["name"]
    for id, value in {
        1: legacy,
        2: sub,
        3: VERSION + ";" + FAMILY["vendor"] + ";" + ps,
        4: family + " " + label,
        5: "Version " + VERSION,
        6: ps,
        8: FAMILY["manufacturer"],
        16: family,
        17: label,
    }.items():
        n.removeNames(nameID=id)
        n.setName(value, id, 3, 1, 1033)
    if not w or weight in (400, 700):
        n.removeNames(nameID=16)
        n.removeNames(nameID=17)
    if not w:
        n.setName(PS + ("Italic" if it else ""), 25, 3, 1, 1033)
    f["meta"] = newTable("meta")
    f["meta"].data = {"dlng": "Latn", "slng": "Latn"}
    n.setName(notice.splitlines()[0], 0, 3, 1, 1033)
    n.setName(
        "This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
        13,
        3,
        1,
        1033,
    )
    n.setName("https://openfontlicense.org", 14, 3, 1, 1033)
    f["OS/2"].fsType = 0
    f["OS/2"].fsSelection = (
        384
        + (1 if it else 0)
        + (32 if weight == 700 else 0)
        + (64 if not it and weight != 700 else 0)
    )
    f["OS/2"].usWeightClass = weight
    f["head"].macStyle = (1 if weight == 700 else 0) + 2 * it
    f["head"].fontRevision = float(VERSION)
    f["hhea"].caretSlopeRise = 1000 if it else 1
    f["hhea"].caretSlopeRun = 165 if it else 0
    if "STAT" in f:
        del f["STAT"]
    if w:
        buildStatTable(
            f,
            [
                dict(
                    tag="wght",
                    name="Weight",
                    values=[dict(value=w, name=style, flags=2 if w == 400 else 0)],
                ),
                dict(
                    tag="ital",
                    name="Italic",
                    values=[
                        dict(value=1, name="Italic")
                        if it
                        else dict(value=0, name="Roman", flags=2, linkedValue=1)
                    ],
                ),
            ],
        )
    else:
        buildStatTable(
            f,
            [
                dict(
                    tag="wght",
                    name="Weight",
                    values=[
                        dict(
                            value=v,
                            name=s,
                            **({"linkedValue": 700, "flags": 2} if v == 400 else {}),
                        )
                        for v, s in styles.items()
                    ],
                ),
                dict(
                    tag="ital",
                    name="Italic",
                    values=[
                        dict(value=1, name="Italic")
                        if it
                        else dict(value=0, name="Roman", flags=2, linkedValue=1)
                    ],
                ),
            ],
        )
        f["prep"] = newTable("prep")
        f["prep"].program = Program()
        f["prep"].program.fromBytecode(bytes.fromhex("b801ff85b0048d"))
        f["gasp"] = newTable("gasp")
        f["gasp"].gaspRange = {65535: 15}
    n.names = [rec for rec in n.names if rec.platformID != 1]
    return ps


def write(out, f, path):
    # Round the components first, just as a text renderer does.
    cmap = f.getBestCmap()
    for c in "¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞":
        g = cmap[ord(c)]
        f["hmtx"][g] = ((3 if c == "⅒" else 2) * f["hmtx"]["one.num"][0] + 250, f["hmtx"][g][1])
    f["hhea"].advanceWidthMax = max(w for w, _ in f["hmtx"].metrics.values())
    f.recalcTimestamp = False
    f.save(out / path)
    f.flavor = "woff2"
    f.save(out / "webfonts" / (Path(path).stem + ".woff2"))


def compile_fonts(out):
    os.environ.setdefault("SOURCE_DATE_EPOCH", "1798329600")

    sync()
    assert notice == Path("LICENSE").read_text()

    for sub in ("ttf", "variable", "webfonts"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    shutil.copyfile("OFL.txt", out / "OFL.txt")
    expected_axis = None
    for it, kind in ((False, "Roman"), (True, "Italic")):
        path = out.parent / (kind + ".ttf")
        subprocess.run(
            [
                "fontmake",
                "-m",
                ROOT / (kind + ".designspace"),
                "-o",
                "variable",
                "--keep-direction",
                "--no-production-names",
                "--output-path",
                path,
                "--verbose",
                "WARNING",
            ],
            check=True,
        )
        vf = TTFont(path)
        from variable import weight_axis

        axis, anchors = weight_axis(vf)
        if (expected_axis is not None and expected_axis != axis) or anchors != sorted(styles):
            raise ValueError(f"Weight axis or named instances disagree in {kind}")
        expected_axis = axis
        for w in styles:
            f = instantiateVariableFont(vf, {"wght": w}, overlap=OverlapMode.REMOVE)
            ps = polish(f, it, w)
            raw = BytesIO()
            f.recalcTimestamp = False
            f.save(raw)
            data = ttfautohint.ttfautohint(
                in_buffer=raw.getvalue(),
                hinting_range_min=8,
                hinting_range_max=48,
                default_script="latn",
                no_info=True,
            )
            f = TTFont(BytesIO(data))
            f["head"].flags |= 8
            # Skip grid fitting only below the ppem where details merge.
            cases = {400: "ǗǛˆˇǖṻ", 500: "ǗǛǖṻȬṎ", 600: "ǖṻȬṎˆˇ", 700: "ĥȟ"}
            limits = {c: 9 if c in "ǗǛ" else 8 for c in ("" if it else cases.get(w, ""))}
            if it and w in (600, 700):
                limits.update(dict.fromkeys("ṤṦ", 8))
            if w == 800:
                limits.update(dict.fromkeys("ṐṒ", 8))
            if w == 600 and not it:
                limits.update(dict.fromkeys("ḔḖ", 9))
            if w >= 700:
                limits["€"] = 36 if w == 800 else 20
            if w == 800:
                limits["e"] = 14 if it else 13
            # MPPEM PUSHB limit GT IF ... EIF. Reverse the test for the two
            # stems where grid fitting diverges only above 43 ppem.
            guards = {c: (limit, 0x52) for c, limit in limits.items()}
            if it and w == 800:
                guards.update(dict.fromkeys("jȷ", (44, 0x50)))  # LT
            # Keep the neighboring sizes hinted. Only these grids collapse
            # distinct marks when an application thresholds the grayscale mask.
            exceptions = {
                (False, 300): ("UƯ", 18),
                (False, 400): ("ÀÁÈÉ", 16),
                (True, 400): ("ì", 24),
                (True, 500): ("ªº", 16),
                (False, 800): ("àá", 18),
                (False, 700): ("ỂẾ", 24),
            }
            if (it, w) in exceptions:
                chars, size = exceptions[it, w]
                guards.update(dict.fromkeys(chars, (size, 0x55)))  # NEQ
            # Preserve accents on low-resolution monochrome displays.
            small = {
                300: ("Ó", "ÓÚ"),
                400: ("ìÓéèù", "ÓÚÈé"),
                500: ("ÌíÓÁÚÀ", "Ó"),
                600: ("ÍÌíÓÁÉÚÈÀéáóòèù", "ÍÌÓÁÀéàáóò"),
                700: ("ÍÌíìÓÁÉÚÈÀéáóúèù", "ÍÌìÓÉéàáòèù"),
                800: ("ÍÌÓÁÉÚÈÀéáóèù", "ÍÌíÓÁÉÚÈÀéàó"),
            }
            guards.update(dict.fromkeys(small[w][it], (15, 0x52)))
            if it and w == 500:
                guards["ì"] = (18, 0x55)
            for c, (limit, comparison) in guards.items():
                program = f["glyf"][f.getBestCmap()[ord(c)]].program
                program.fromBytecode(
                    bytes([0x4B, 0xB0, limit, comparison, 0x58])
                    + program.getBytecode()
                    + bytes([0x59])
                )
            write(out, f, "ttf/" + ps + ".ttf")
        polish(vf, it)
        from variable import calibrate, overlap_flags

        calibrate(vf, out.parent / (kind + "-ink.json"))
        for inst in vf["fvar"].instances:
            label = vf["name"].getDebugName(inst.subfamilyNameID).replace(" ", "")
            inst.postscriptNameID = vf["name"].addName(PS + "-" + label, platforms=((3, 1, 1033),))
        overlap_flags(vf, kind, out.parent)
        write(out, vf, "variable/" + PS + ("-Italic" if it else "") + "[wght].ttf")
    (out / "webfonts" / CSS).write_text(web_css(), encoding="utf-8")


if __name__ == "__main__":
    with staging() as tmp:
        out = tmp / "fonts"
        compile_fonts(out)
        for path in distribution(out):
            if path.suffix in (".ttf", ".woff2"):
                with TTFont(path) as check:
                    if check["name"].getDebugName(5) != "Version " + VERSION:
                        raise ValueError(path)
        dest = Path("fonts") if KEY == DEFAULT else Path("Build/work/families") / KEY / "fonts"
        if dest.exists() and any(dest.iterdir()):
            distribution(dest, installed=True)
        work = Path("Build/work") if KEY == DEFAULT else dest.parent
        reports = {work / p.name: p for p in tmp.glob("*.json")}
        install({dest: out, **reports})
