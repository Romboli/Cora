"""Check source synchronization without touching the working tree.

Run with make test. A version edit must change release metadata only.
"""

from shutil import copy2

import metadata
import pytest
from fontTools.misc import plistlib


def test_source_metadata():
    metadata.sync()


def test_version_sync(tmp_path, monkeypatch):
    src = next(metadata.ROOT.glob("*.ufo/fontinfo.plist"))
    dest = tmp_path / src
    dest.parent.mkdir(parents=True)
    copy2(src, dest)
    for filename in ["LICENSE", "OFL.txt", "fontbakery.yaml"]:
        copy2(filename, tmp_path)
    monkeypatch.chdir(tmp_path)
    before = plistlib.loads(dest.read_bytes())
    monkeypatch.setattr(metadata, "VERSION", f"{before['versionMajor'] + 1}.001")
    with pytest.raises(ValueError, match="Stale metadata"):
        metadata.sync()
    assert plistlib.loads(dest.read_bytes()) == before
    metadata.sync(write=True)
    metadata.sync()
    assert plistlib.loads(dest.read_bytes()) == dict(
        before, versionMajor=before["versionMajor"] + 1, versionMinor=1
    )
    monkeypatch.setitem(metadata.FAMILY, "vendor", "TEST")
    with pytest.raises(ValueError, match="fontbakery.yaml"):
        metadata.sync()
    metadata.sync(write=True)
    assert 'vendor_id: "TEST"' in (tmp_path / "fontbakery.yaml").read_text()
    assert plistlib.loads(dest.read_bytes())["openTypeOS2VendorID"] == "TEST"


def test_bad_config_preserves_sources(tmp_path, monkeypatch):
    src = next(metadata.ROOT.glob("*.ufo/fontinfo.plist"))
    dest = tmp_path / src
    dest.parent.mkdir(parents=True)
    copy2(src, dest)
    original = dest.read_bytes()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(metadata, "VERSION", "99.001")
    (tmp_path / "fontbakery.yaml").write_text("invalid: true")
    with pytest.raises(ValueError, match="vendor_id"):
        metadata.sync(write=True)
    assert dest.read_bytes() == original


@pytest.mark.parametrize("target", ["OFL.txt", "LICENSE"])
def test_damaged_license(tmp_path, monkeypatch, target):
    for filename in ["LICENSE", "OFL.txt", "fontbakery.yaml"]:
        copy2(filename, tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / target).write_text("Copyright\n")
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError, match="OFL body"):
        metadata.sync(write=True)
    assert all(p.read_bytes() == data for p, data in before.items())


def test_bad_vendor(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(metadata.FAMILY, "vendor", 'AB"C')
    with pytest.raises(ValueError, match="vendor"):
        metadata.sync(write=True)


def test_tag():
    metadata.validate_tag("v" + metadata.VERSION)
    with pytest.raises(ValueError):
        metadata.validate_tag("v99.001")
