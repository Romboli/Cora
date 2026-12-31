"""Run offline FontBakery checks without overwriting a valid report on failure.

Invoked by make quality after make subsets. Run from the repository root.
"""

import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from metadata import DOCS
from presentation import apply_typography
from outputs import install, staging
from qa_summary import bakery_totals
from stage import STAGE, WORK


def check(group, directory, reports, cwd=None):
    universal = group in {"variable", "ttf"}
    args = ["check-universal"] if universal else ["check-googlefonts", "-F"]
    output = reports / f"{group}.json"
    subprocess.run(
        [
            "fontbakery",
            *args,
            "--configuration",
            Path("fontbakery.yaml").resolve(),
            "--skip-network",
            "--succinct",
            "-l",
            "WARN",
            "--json",
            output,
            "--html",
            output.with_suffix(".html"),
            *sorted(directory.glob("*.ttf")),
        ],
        cwd=cwd,
        check=True,
    )
    # External tools include the temporary checkout and host font directories.
    for report in (output, output.with_suffix(".html")):
        text = report.read_text()
        if directory.is_absolute():
            text = text.replace(str(directory), directory.name)
        text = text.replace(str(directory.resolve()), directory.name)
        if cwd:
            text = text.replace(str(cwd), ".")
        text = text.replace("/" + "System/Library/Fonts/", "")
        report.write_text(text)
    bakery_totals(json.loads(output.read_text()), group)
    apply_typography(output.with_suffix(".html"))


def run():
    with staging() as tmp:
        reports = tmp / "reports"
        reports.mkdir()
        for group in ("variable", "ttf"):
            check(group, Path("fonts") / group, reports)
        binary = tmp / "binary"
        shutil.copytree("fonts/variable", binary)
        (binary / "article").mkdir()
        for name in ("ARTICLE.en_us.html", "Specimen.png"):
            shutil.copyfile(DOCS / name, binary / "article" / name)
        shutil.copyfile("OFL.txt", binary / "OFL.txt")
        check("googlefonts", binary, reports)
        # Isolate the candidate from the repository's second license file.
        with TemporaryDirectory(prefix="cora-preflight-") as folder:
            root = Path(folder)
            family = root / "ofl" / STAGE.name
            shutil.copytree(STAGE, family)
            shutil.copytree("tests/shaping", root / "tests/shaping")
            check("preflight", family, reports, cwd=root)
        install({WORK / p.name: p for p in reports.iterdir()})


if __name__ == "__main__":
    run()
