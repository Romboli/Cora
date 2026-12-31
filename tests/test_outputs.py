"""Exercise failure recovery for the build and release pipeline.

Run with make test. All destructive scenarios use pytest's temporary workspace.
"""

from pathlib import Path
from zipfile import ZipFile
from shutil import copytree

import metadata
import copy
import pytest
import release
from metadata import PS, VERSION, distribution, identifier
from outputs import confined, write_files


@pytest.mark.parametrize("backup", [True, False])
def test_interrupted_install(tmp_path, monkeypatch, backup):
    monkeypatch.chdir(tmp_path)
    a, b = Path("first"), Path("second")
    a.write_bytes(b"one")
    b.write_bytes(b"two")
    replace = Path.replace

    def interrupt(src, dest):
        if backup and src == b:
            replace(src, dest)
            raise KeyboardInterrupt
        if dest == b and src.read_bytes() == b"changed":
            raise KeyboardInterrupt
        return replace(src, dest)

    monkeypatch.setattr(Path, "replace", interrupt)
    with pytest.raises(KeyboardInterrupt):
        write_files({a: b"changed", b: b"changed"})
    assert (a.read_bytes(), b.read_bytes()) == (b"one", b"two")


def test_confined_outputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("link").symlink_to(tmp_path, target_is_directory=True)
    for path in ["link/file", "../file", tmp_path / "file"]:
        with pytest.raises(ValueError):
            confined(path)
    for name in ["", "../Cora", "A/B", "/Cora"]:
        with pytest.raises(ValueError):
            identifier(name)


def test_package_integrity(tmp_path, monkeypatch):
    for directory in ("fonts", "documentation"):
        copytree(directory, tmp_path / directory)
    for name in ("OFL.txt", "AUTHORS.txt", "CONTRIBUTORS.txt"):
        (tmp_path / name).write_bytes(Path(name).read_bytes())
    for name in ("scripts/proof.html", "tests/data/reading.txt", "tests/data/samples.json"):
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(Path(name).read_bytes())
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(release, "sync", lambda: None)
    root = Path("Build/work")
    root.mkdir(parents=True)
    archive = root / f"{PS}-{VERSION}.zip"
    archive.write_bytes(b"previous")
    stage = root / "candidate"
    stage.mkdir()
    with pytest.raises(FileNotFoundError, match="index.html"):
        release.package(stage)
    assert archive.read_bytes() == b"previous"
    proof = root / "proof/index.html"
    proof.parent.mkdir()
    proof.symlink_to(archive.resolve())
    with pytest.raises(ValueError, match="linked"):
        release.package(stage)
    proof.unlink()
    proof.write_bytes(b"proof")
    with monkeypatch.context() as patch:
        expected = release.render()
        patch.setattr(release, "render", lambda: expected)
        with pytest.raises(ValueError, match="Stale proof"):
            release.package(stage)
    import proof as tool

    csv = root / "Languages.csv"
    csv.write_bytes(b"previous")
    proof.write_text(expected)
    assert csv.read_bytes() == b"previous"
    previous = proof.read_bytes()
    italic = Path(f"fonts/webfonts/{PS}-Italic[wght].woff2")
    italic.rename(hidden := italic.with_suffix(".missing"))
    with pytest.raises(FileNotFoundError, match="Italic"):
        tool.generate()
    assert (proof.read_bytes(), csv.read_bytes()) == (previous, b"previous")
    hidden.rename(italic)
    css = Path("fonts/webfonts") / metadata.CSS
    original = css.read_bytes()
    for broken in (
        b"",
        original.replace(b"italic", b"normal"),
        original.replace(b".woff2", b".ttf"),
    ):
        css.write_bytes(broken)
        with pytest.raises(ValueError, match="Invalid web stylesheet"):
            release.package(stage)
        assert archive.read_bytes() == b"previous"
    css.write_bytes(original)
    license_path = Path("fonts/OFL.txt")
    license_path.write_text("truncated")
    with pytest.raises(ValueError, match="license mismatch"):
        release.package(stage)
    license_path.write_bytes(Path("OFL.txt").read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(release, "VERSION", "99.001")
        with pytest.raises(ValueError, match="Version mismatch"):
            release.package(stage)
    release.package(stage)
    with ZipFile(archive) as package:
        assert package.read("proof/index.html") == proof.read_bytes()
        assert package.read("SHA256SUMS") == (root / "SHA256SUMS").read_bytes()
    Path("fonts/webfonts/unexpected.css").touch()
    with pytest.raises(ValueError, match="unexpected.css"):
        distribution(Path("fonts"))


def test_previous_release_inventory(monkeypatch):
    root = Path("fonts")
    original = distribution(root)
    monkeypatch.setattr(metadata, "PS", "Renamed")
    with pytest.raises(ValueError):
        distribution(root)
    assert distribution(root, installed=True) == original


def test_incomplete_bakery_report(monkeypatch):
    from qa_summary import bakery_totals, BAKERY_CHECKS, check_digest, REVIEWED_SKIPS

    monkeypatch.setitem(REVIEWED_SKIPS, "preflight", check_digest([]))

    monkeypatch.setitem(
        BAKERY_CHECKS, "googlefonts", check_digest(['[["first"], null]', '[["second"], null]'])
    )

    report: dict = {
        "sections": [
            {"checks": [{"result": "PASS", "key": [name]} for name in ("first", "second")]}
        ],
        "result": {"PASS": 2, "(not finished)": 0},
    }
    assert bakery_totals(report, "preflight")["PASS"] == 2
    wrong = copy.deepcopy(report)
    wrong["sections"][0]["checks"][0]["filename"] = "missing.ttf"
    with pytest.raises(ValueError, match="inventory"):
        bakery_totals(wrong, "preflight")
    for status in ("ERROR", "FAIL"):
        failed = copy.deepcopy(report)
        failed["sections"][0]["checks"][0]["result"] = status
        failed["result"] = {"PASS": 1, status: 1}
        with pytest.raises(ValueError, match="Failed"):
            bakery_totals(failed, "preflight")
    skipped = copy.deepcopy(report)
    skipped["sections"][0]["checks"][0]["result"] = "SKIP"
    skipped["result"] = {"PASS": 1, "SKIP": 1}
    with pytest.raises(ValueError, match="skip change"):
        bakery_totals(skipped, "preflight")
    report["sections"][0]["checks"].pop()
    with pytest.raises(ValueError):
        bakery_totals(report, "preflight")
    report["result"]["PASS"] = 1
    with pytest.raises(ValueError):
        bakery_totals(report, "preflight")


def test_clean(tmp_path, monkeypatch):
    from outputs import clean

    monkeypatch.chdir(tmp_path)
    clean()
    work = Path("other/work")
    work.mkdir(parents=True)
    sentinel = work / "keep"
    sentinel.touch()
    build = Path("Build")
    build.symlink_to(work.parent, target_is_directory=True)
    with pytest.raises(ValueError, match="linked"):
        clean()
    assert sentinel.exists()
    build.unlink()
    build.mkdir()
    (build / "work").mkdir()
    neighbor = build / "tool"
    neighbor.touch()
    clean()
    assert neighbor.exists() and not (build / "work").exists()


@pytest.mark.parametrize("flags", ["", "i"])
def test_failed_release(tmp_path, monkeypatch, flags):
    monkeypatch.setenv("MAKEFLAGS", flags)
    import subprocess

    copytree("fonts", tmp_path / "fonts")
    monkeypatch.chdir(tmp_path)
    for name in ("sources", "documentation", "scripts", "tests"):
        Path(name).mkdir()
    for name in (
        "pyproject.toml",
        "project.toml",
        "fontbakery.yaml",
        "OFL.txt",
        "LICENSE",
        "AUTHORS.txt",
        "CONTRIBUTORS.txt",
    ):
        Path(name).touch()
    work = Path("Build/work")
    work.mkdir(parents=True)
    archive = work / f"{PS}-{VERSION}.zip"
    archive.write_bytes(b"approved")
    Path("Makefile").write_text(
        "verify-release:\n\tmkdir -p fonts Build/work\n\techo candidate > fonts/OFL.txt\n"
        f"\techo candidate > {archive}\n\tfalse\n"
    )

    def snapshot():
        return {
            p: p.read_bytes()
            for root in (Path("fonts"), work)
            for p in root.rglob("*")
            if p.is_file()
        }

    approved = snapshot()
    with pytest.raises(subprocess.CalledProcessError):
        release.release()
    assert snapshot() == approved


def test_variable_only_checkout(tmp_path):
    from shutil import copytree

    root = tmp_path / "fonts"
    copytree("fonts/variable", root / "variable")
    assert len(distribution(root, installed=True)) == 2
    with pytest.raises(ValueError):
        distribution(root)
    (root / "unrelated").touch()
    with pytest.raises(ValueError):
        distribution(root, installed=True)


def test_locked_checkout(tmp_path):
    import subprocess
    from shutil import copyfile

    (tmp_path / "scripts").mkdir()
    for file in ("Makefile", "scripts/locked.py"):
        copyfile(file, tmp_path / file)
    (tmp_path / "scripts/tasks.mk").write_text(
        "hold:\n\t@echo ready\n\t@read line\nclean:\n\t@touch accepted\n"
    )
    with subprocess.Popen(
        ["make", "-s", "hold"],
        cwd=tmp_path,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as holder:
        try:
            assert holder.stdout is not None
            assert holder.stdout.readline().strip() == "ready"
            result = subprocess.run(["make", "clean"], cwd=tmp_path, capture_output=True, text=True)
            assert result.returncode and "Another Cora task" in result.stderr
            assert not (tmp_path / "accepted").exists()
        finally:
            holder.communicate("done\n", timeout=10)
    subprocess.run(["make", "clean"], cwd=tmp_path, check=True)
    assert (tmp_path / "accepted").exists()


def test_family_documentation(monkeypatch, tmp_path):
    import documentation as docs

    assert docs.render() == {p: p.read_bytes() for p in (docs.PAGE, docs.ARTICLE)}
    page = tmp_path / "README.md"
    monkeypatch.setattr(docs, "PAGE", page)
    page.write_text("No boundary")
    with pytest.raises(ValueError, match="boundary"):
        docs.render()
    page.write_text(docs.NOTES + "\nPersonal notes\n")
    monkeypatch.setitem(docs.config, "editorial", {"paragraphs": ["{name} & accents"]})
    files = docs.render()
    assert b"Personal notes" in files[page] and b"Personal notes" not in files[docs.ARTICLE]
    assert b" & accents" in files[page] and b" &amp; accents" in files[docs.ARTICLE]
    with pytest.raises(ValueError, match="auxiliary inventory"):
        docs.coverage([], {"orphan": "No such language"})
