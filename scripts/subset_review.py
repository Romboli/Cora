"""Verify offline subset delivery against the reviewed list of language gaps.

Run make subsets for focused regression checks or make quality for the full profile.
"""

import io
from hashlib import sha256
import json
import os
import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

import gflanguages
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from gfsubsets import CodepointsInSubset
from metadata import FAMILY, STYLES, PS
from stage import STAGE, WORK
from presentation import apply_typography
from outputs import install, staging

TOFU = "googlefonts/tofu"
GAPS = "googlefonts/metadata/unreachable_subsetting"
# One record per message. Lingala has two code points in one finding.
EXPECTED = [
    ("Aleut", "specimen 16", "0302"),
    ("Amarakaeri", "specimen 16", "0331"),
    ("Chickasaw", "poster md", "0331"),
    ("Dar Daju Daju", "masthead partial", "0330"),
    ("Idoma", "specimen 16", "0452"),
    ("Lingala", "specimen 16", "0302 030C"),
    ("Nuer", "masthead full", "0331"),
    ("Otomi, Mezquital", "specimen 16", "0331"),
    ("Secoya", "specimen 16", "0331"),
    ("Siona", "poster lg", "0331"),
    ("Ticuna", "specimen 16", "0331"),
    ("Uduk", "specimen 16", "0331"),
]


def compare(label, observed, expected):
    actual, baseline = Counter(observed), Counter(expected)
    if actual != baseline:
        raise ValueError(
            f"{label} changed. Added: {actual - baseline}. Removed: {baseline - actual}"
        )


# Per-input checks in the pinned Fontspector Google Fonts profile.
VARIABLES = [str(STAGE / f"{PS}{suffix}[wght].ttf") for suffix in ("", "-Italic")]
PROFILE = {
    str(STAGE): "6db753567e479d06b5f9b2b52962109e0aa6cf94cc0f71d116dd73e6324ca613",
    str(STAGE / "METADATA.pb"): "6117ac8c5cb51a88bdb9487ac501a3c69e9f372f9e03377fac9beb543dc5e22e",
    str(STAGE / "OFL.txt"): "958e66f2ae9d0b28ee98b4f5af0dce3362a742e40b20639a69dbb357c79a2943",
    str(
        STAGE / "article/ARTICLE.en_us.html"
    ): "0141f9007675845092d65536119969141edd8415f681a093c2a9f584eec60c5a",
    **dict.fromkeys(VARIABLES, "1768ee5ebdaa4d9332d31303951600fb8aaf87a34a6b83910ee8bbb594b24936"),
}


def check_digest(ids):
    return sha256("\n".join(sorted(ids)).encode()).hexdigest()


# The pinned offline run may skip only the reviewed input/check/reason triples.
REVIEWED_SKIPS = "a402f9ce42a1cd85fbd81301d8a9dd8fc6597e4086a956e2dd69d3ccb6094f3d"


def verify_profiles(report):
    profiles = {}
    skipped: list[str] = []
    totals: Counter[str] = Counter()
    for path, groups in report["results"].items():
        checks = [c for group in groups.values() for c in group]
        ids = {c["check_id"] for c in checks}
        if len(ids) != len(checks) or any(not c["subresults"] for c in checks):
            raise ValueError(f"Duplicate or empty checks in {path}")
        profiles[path] = check_digest(ids)
        skipped.extend(
            json.dumps((path, c["check_id"], i.get("code")))
            for c in checks
            for i in c["subresults"]
            if i["severity"] == "SKIP"
        )
        totals.update(i["severity"] for c in checks for i in c["subresults"])
    if set(totals) - {"PASS", "INFO", "WARN", "SKIP", "FAIL", "ERROR"}:
        raise ValueError("Unknown Fontspector status")
    if check_digest(skipped) != REVIEWED_SKIPS:
        raise ValueError("Unreviewed Fontspector skip change")
    if profiles != PROFILE or totals != Counter(report["summary"]):
        raise ValueError("Incomplete Fontspector coverage or inconsistent summary")


def check_findings(report, focused=False):
    if not focused:
        verify_profiles(report)
    cases, warnings = [], []
    for sections in report["results"].values():
        for checks in sections.values():
            for check in checks:
                key = check["check_id"]
                for item in check["subresults"]:
                    msg = item.get("message", "")
                    if not focused and key not in (TOFU, GAPS):
                        if (
                            key == "googlefonts/axes_match"
                            and item["severity"] == "ERROR"
                            and msg
                            == "Error: Network access is disabled, but this check requires it"
                        ):
                            continue
                        if item["severity"] not in ("ERROR", "FAIL", "FATAL"):
                            continue
                    status = (key, item["severity"], item.get("code"))
                    if status == (TOFU, "FAIL", "missing-subsetted"):
                        match = re.search(
                            r"render the (.+?) sample text for language (.+?), but", msg
                        )
                        if not match:
                            raise ValueError(msg)
                        points = sorted(re.findall(r"U\+([0-9A-F]{4,6})", msg))
                        cases.append((match[2], match[1], " ".join(points)))
                    elif status == (GAPS, "WARN", "unreachable-subsetting"):
                        # The CLI truncates this list. Check its preview and independently
                        # compute every missing mapping below using pinned gfsubsets.
                        warnings.append(
                            (
                                Path(msg.split(": ", 1)[0]).name,
                                tuple(sorted(re.findall(r"U\+[0-9A-F]{4,6}", msg))),
                                re.findall(r"and (\d+) others", msg)[0],
                            )
                        )
                    else:
                        raise ValueError(f"Unexpected result {status}: {msg}")
    compare("Sample cases", cases, EXPECTED)
    preview = tuple(Path("tests/subset-gaps.txt").read_text().split()[:9])
    compare(
        "Coverage warnings",
        warnings,
        [(p.name, preview, "139") for p in Path("fonts/variable").glob("*.ttf")],
    )
    if focused and report["summary"] != {"FAIL": len(EXPECTED), "WARN": 2}:
        raise ValueError(report["summary"])


def check_fonts():
    declared = re.findall(r'^subsets: "([^"]+)"', (STAGE / "METADATA.pb").read_text(), re.M)
    compare("Declared subsets", declared, FAMILY["googlefonts"]["subsets"])
    covered = set().union(*(CodepointsInSubset(s) for s in declared if s != "menu"))
    gaps = Path("tests/subset-gaps.txt").read_text().split()
    languages = {lang.name: lang for lang in gflanguages.LoadLanguages().values()}
    samples = []
    for name, field, points in EXPECTED:
        source = getattr(languages[name].sample_text, field.replace(" ", "_"))
        sample = unicodedata.normalize("NFC", source.replace("\n", ""))
        if not all(chr(int(cp, 16)) in sample for cp in points.split()):
            raise ValueError(f"Review updated {name} specimen")
        samples.append(sample)
    files = sorted(p for p in Path("fonts").rglob("*") if p.suffix in (".ttf", ".woff2"))
    compare(
        "Binary formats", [p.suffix for p in files], [".ttf", ".woff2"] * (2 * (len(STYLES) + 1))
    )
    for path in files:
        with TTFont(path) as font:
            cmap = font.getBestCmap()
            compare(str(path), [f"U+{cp:04X}" for cp in cmap.keys() - covered], gaps)
            for cp in {int(c, 16) for _, _, points in EXPECTED for c in points.split()}:
                glyph = cmap.get(cp)
                if not glyph or glyph == ".notdef" or not font["glyf"][glyph].numberOfContours:
                    raise ValueError(f"{path}: empty or missing U+{cp:04X}")
            font.flavor = None
            binary = io.BytesIO()
            font.save(binary)
        face = hb.Font(hb.Face(binary.getvalue()))
        for case, sample in zip(EXPECTED, samples):
            buffer = hb.Buffer()
            buffer.add_str(sample)
            buffer.guess_segment_properties()
            hb.shape(face, buffer)
            if not buffer.glyph_infos or any(g.codepoint == 0 for g in buffer.glyph_infos):
                raise ValueError(f"{path}: missing glyph in {case}")
    return {"files": len(files), "runs": len(files) * len(samples), "gaps": len(gaps)}


def run(focused):
    with staging() as tmp:
        output = tmp / ("subset-check.json" if focused else "fontspector.json")
        changes = {WORK / output.name: output}
        args = [
            os.environ.get("FONTSPECTOR", "fontspector"),
            "-p",
            "googlefonts",
            "--skip-network",
            "--succinct",
            "--json",
            output,
        ]
        if focused:
            args.extend(
                ["-c", TOFU, "-c", GAPS, STAGE / "METADATA.pb", *sorted(STAGE.glob("*.ttf"))]
            )
        else:
            html = output.with_suffix(".html")
            changes[WORK / html.name] = html
            args.extend(
                ["--html", html, *sorted(STAGE.glob("*")), *sorted((STAGE / "article").glob("*"))]
            )
        result = subprocess.run(args)
        if result.returncode not in (0, 1):
            raise subprocess.CalledProcessError(result.returncode, args)
        report = json.loads(output.read_text())
        check_findings(report, focused=focused)
        if focused:
            print("Subset baseline matched. Original findings retained.", check_fonts())
        else:
            apply_typography(html)
            print("Fontspector offline profile (including reviewed findings):", report["summary"])
        install(changes)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full", action="store_true", help="Validate the full offline Fontspector profile"
    )
    run(focused=not parser.parse_args().full)
