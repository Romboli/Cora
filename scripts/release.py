"""Package the tested distribution without publishing it.

Run through make release after the native, browser and Google Fonts checks.
"""

import os
import shutil
import subprocess
import sys
from hashlib import sha256
from io import BytesIO
from fontTools.ttLib import TTFont
from proof import render, revision
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from outputs import staging, install, confined
from documentation import GENERATED
from metadata import DOCS, DEFAULT, KEY, distribution, PS, VERSION, sync


def package(tmp):
    sync()
    root = Path("Build/work")
    files = distribution(Path("fonts"))
    files.extend(
        [Path("OFL.txt"), Path("AUTHORS.txt"), Path("CONTRIBUTORS.txt"), DOCS / "Specimen.png"]
    )
    output = tmp / f"{PS}-{VERSION}.zip"
    proof = root / "proof/index.html"
    entries = {str(p): p for p in files}
    entries["proof/index.html"] = proof
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        hashes = []
        for name, src in entries.items():
            data = confined(src).read_bytes()
            if src.suffix in {".ttf", ".woff2"}:
                with TTFont(BytesIO(data)) as font:
                    if font["name"].getDebugName(5) != "Version " + VERSION or round(
                        font["head"].fontRevision, 3
                    ) != float(VERSION):
                        raise ValueError(f"Version mismatch: {src}")
            if src == proof and data != render().encode():
                raise ValueError("Stale proof. Run make browser.")
            if name == "OFL.txt" and data != archive.read("fonts/OFL.txt"):
                raise ValueError("Distribution license mismatch")
            hashes.append(f"{sha256(data).hexdigest()}  {name}\n")
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        manifest = "".join(hashes)
        archive.writestr(ZipInfo("SHA256SUMS"), manifest)
    with ZipFile(output) as archive:
        if (
            archive.testzip() is not None
            or archive.namelist() != [*entries, "SHA256SUMS"]
            or archive.read("SHA256SUMS") != manifest.encode()
        ):
            raise ValueError("Invalid release archive")
        for line in manifest.splitlines():
            expected, name = line.split("  ", 1)
            if sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError(name)
    checks = tmp / "SHA256SUMS"
    checks.write_text(manifest)
    install({root / checks.name: checks, root / output.name: output})
    print(root / output.name)


def release():
    """Promote only a complete, verified candidate, including its reports."""
    if KEY != DEFAULT:
        raise ValueError("Only the default family has reviewed release fixtures")
    fonts = confined("fonts")
    if fonts.exists() and any(fonts.iterdir()):
        distribution(fonts, installed=True)
    with staging() as candidate:
        for name in ("sources", "documentation", "scripts", "tests"):
            shutil.copytree(name, candidate / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in (
            "Makefile",
            "project.toml",
            "pyproject.toml",
            "fontbakery.yaml",
            "OFL.txt",
            "LICENSE",
            "AUTHORS.txt",
            "CONTRIBUTORS.txt",
        ):
            shutil.copyfile(name, candidate / name)
        # Node resolves Playwright from the checkout above the staging directory.
        env = dict(os.environ, CORA_REVISION=revision())
        policy = Path(".git/cora-privacy")
        if policy.is_file():
            env["CORA_PRIVACY_FILE"] = str(policy.resolve())
        # The outer make may be configured to ignore failed commands.
        for key in ("MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS", "MAKEOVERRIDES"):
            env.pop(key, None)
        subprocess.run(
            ["make", "verify-release"],
            cwd=candidate,
            check=True,
            env=env,
        )
        work = Path("Build/work")
        reports = candidate / work
        distribution(candidate / fonts)
        if not (reports / f"{PS}-{VERSION}.zip").is_file():
            raise ValueError("Missing release archive")
        changes = {
            fonts: candidate / fonts,
            **{p: candidate / p for p in GENERATED},
        }
        changes.update({work / p.name: p for p in reports.iterdir() if p.name != "swift-cache"})
        install(changes)


if __name__ == "__main__":
    if sys.argv[1:] == ["--package"]:
        with staging() as tmp:
            package(tmp)
    else:
        release()
