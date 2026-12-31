"""Prepare the five downloadable assets after make release verifies the full ZIP.

Called from Makefile inside the candidate workspace. Publication is separate.
"""

from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from privacy import check_assets
from metadata import PS, VERSION
from qa_summary import PROFILES, WORK


def archive(dest, entries):
    with ZipFile(dest, "w") as output:
        for name, source in entries.items():
            output.writestr(ZipInfo(name), source.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(dest) as check:
        assert check.namelist() == list(entries) and check.testzip() is None
        for name, source in entries.items():
            assert check.read(name) == source.read_bytes()


def assets():
    stem = f"{PS}-{VERSION}"
    root = WORK / "assets"
    root.mkdir()
    copyfile(WORK / f"{stem}.zip", root / f"{stem}.zip")
    copyfile(WORK / "proof/index.html", root / f"{stem}-Proof.html")
    web = Path("fonts/webfonts")
    license = Path("OFL.txt")
    files = {p.name: p for p in sorted(web.iterdir()) if p.suffix == ".css" or "[wght]" in p.name}
    assert len(files) == 3
    archive(root / f"{stem}-Web.zip", {**files, license.name: license})
    qa = {f"{k}.{ext}": WORK / f"{k}.{ext}" for k in PROFILES for ext in ("html", "json")}
    for name in ("Quality.html", "Languages.csv", "spacing.json"):
        qa[name] = WORK / name
    archive(root / f"{stem}-Quality.zip", {**qa, license.name: license})
    hashes = "".join(
        f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(root.iterdir())
    )
    (root / "SHA256SUMS").write_text(hashes)
    check_assets(root)


if __name__ == "__main__":
    assets()
