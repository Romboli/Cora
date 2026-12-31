"""Read release metadata and derive named weights from the upright designspace.

Used by build, staging and proof generation. Run make metadata after editing family.toml.
"""

import os
import re
from hashlib import sha256
import yaml
from outputs import write_files
import tomllib
from pathlib import Path

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc import plistlib
from fontTools.ttLib import TTFont

PROJECT = tomllib.loads(Path("project.toml").read_text())["project"]
DEFAULT = PROJECT["default_family"]
KEY = os.environ.get("CORA_FAMILY", DEFAULT)
if not re.fullmatch("[A-Za-z][A-Za-z0-9]*", KEY):
    raise ValueError("Invalid family directory")
ROOT = Path("sources") / KEY
DOCS = Path("documentation") / KEY
CSS = KEY.lower() + ".css"
config = tomllib.loads((ROOT / "family.toml").read_text())
if PROJECT.keys() & config["family"].keys() or PROJECT["license"] != "OFL-1.1":
    raise ValueError("Conflicting family metadata or unsupported license")
FAMILY = PROJECT | config["family"] | {"googlefonts": config["googlefonts"]}
NAME = FAMILY["name"]


def identifier(name):
    if not re.fullmatch(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*", name):
        raise ValueError("Unsafe family name")
    return name.replace(" ", "")


PS = identifier(NAME)
VERSION = FAMILY["version"]
if not re.fullmatch(r"[0-9]+\.[0-9]{3}", VERSION) or len(FAMILY["vendor"]) != 4:
    raise ValueError(
        "Expected a major.minor version with three minor digits and a four-character vendor ID"
    )
DESIGN = DesignSpaceDocument.fromfile(ROOT / "Roman.designspace")
STYLES = {int(i.location["Weight"]): i.styleName for i in DESIGN.instances}
COPYRIGHT = (
    f"Copyright {FAMILY['copyright_year']} The "
    f"{PROJECT['manufacturer']} {PROJECT['collection']} "
    f"Project Authors ({FAMILY['repository']})"
)


def validate_tag(tag):
    if tag != "v" + VERSION:
        raise ValueError(f"Expected tag v{VERSION}, got {tag}")


def sync(write=False):
    if not re.fullmatch(r"[A-Za-z0-9]{4}", FAMILY["vendor"]):
        raise ValueError("Expected four ASCII letters or digits for vendor")
    major, minor = map(int, VERSION.split("."))
    fields = dict(
        familyName=NAME,
        versionMajor=major,
        versionMinor=minor,
        copyright=COPYRIGHT,
        openTypeOS2VendorID=FAMILY["vendor"],
        openTypeNameManufacturer=FAMILY["manufacturer"],
        openTypeNameDesigner=FAMILY["designer"],
        openTypeNameDesignerURL=FAMILY["website"],
        openTypeNameManufacturerURL=FAMILY["website"],
    )
    stale = {}
    for p in ROOT.glob("*.ufo/fontinfo.plist"):
        info = plistlib.loads(p.read_bytes())
        if any(info.get(k) != v for k, v in fields.items()):
            info.update(fields)
            stale[p] = plistlib.dumps(info)
    for p in ROOT.glob("*.designspace"):
        doc = DesignSpaceDocument.fromfile(p)
        entries = doc.sources + doc.instances
        if any(item.familyName != NAME for item in entries):
            for item in entries:
                item.familyName = NAME
            stale[p] = doc.tostring(encoding="utf-8")
    # FontBakery reads its own configuration before any project code runs.
    bakery = Path("fontbakery.yaml")
    config = bakery.read_text()
    updated, fields_found = re.subn(
        r"(?m)^vendor_id:.*$", f'vendor_id: "{FAMILY["vendor"]}"', config
    )
    if fields_found != 1:
        raise ValueError("Expected one vendor_id in fontbakery.yaml")
    if yaml.safe_load(updated)["vendor_id"] != FAMILY["vendor"]:
        raise ValueError("Invalid vendor_id")
    if updated != config:
        stale[bakery] = updated.encode()
    for p in map(Path, ["LICENSE", "OFL.txt"]):
        body = p.read_text().partition("\n")[2]
        # Only the attribution line varies in the approved OFL 1.1 text.
        if (
            sha256(body.encode()).hexdigest()
            != "3e30b6b3044d4856ed99ccefb56c67e194aa1df1a66c7c56d73175999e54861f"
        ):
            raise ValueError(f"Unexpected OFL body: {p}")
        notice = COPYRIGHT + "\n" + body
        if p.read_text() != notice:
            stale[p] = notice.encode()
    if stale and write:
        write_files(stale)
    elif stale:
        raise ValueError(f"Stale metadata in {list(stale)}. Run make metadata.")


def style_label(weight, italic):
    style = STYLES[weight]
    if italic:
        return "Italic" if style == "Regular" else style + " Italic"
    return style


def postscript_name(weight, italic):
    return PS + "-" + style_label(weight, italic).replace(" ", "")


def web_css():
    return "".join(
        f"""@font-face {{
  font-family: '{NAME}';
  font-style: {style};
  font-weight: {min(STYLES)} {max(STYLES)};
  font-display: swap;
  src: url('./{PS}{suffix}[wght].woff2') format('woff2');
}}
"""
        for style, suffix in (("normal", ""), ("italic", "-Italic"))
    )


def distribution(root, *, installed=False):
    if root.is_symlink():
        raise ValueError(f"Linked distribution: {root}")
    if installed:
        # A rename or weight change must still recognize the previous release.
        previous = list((root / "variable").glob("*.ttf"))
        if len(previous) != 2 or any(p.is_symlink() for p in root.rglob("*")):
            raise ValueError("Invalid installed distribution")
        expected = set()
        for path in previous:
            with TTFont(path) as font:
                stem = identifier(font["name"].getBestFamilyName())
                suffix = "-Italic" if font["post"].italicAngle else ""
                expected.add(Path("variable", stem + suffix + "[wght].ttf"))
                for instance in font["fvar"].instances:
                    name = font["name"].getDebugName(instance.postscriptNameID)
                    expected.add(Path("ttf", name + ".ttf"))
    else:
        stems = [PS + "-Italic[wght]", PS + "[wght]"]
        expected = {Path("variable", stem + ".ttf") for stem in stems}
        for weight in STYLES:
            for italic in (False, True):
                expected.add(Path("ttf", postscript_name(weight, italic) + ".ttf"))
    expected.update([Path("webfonts", p.stem + ".woff2") for p in expected])
    expected.update([Path("OFL.txt"), Path("webfonts") / CSS])
    actual = {p.relative_to(root) for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    # A fresh clone contains the two variable references only.
    if installed and actual == {p for p in expected if p.parent.name == "variable"}:
        return sorted(root / p for p in actual)
    if actual != expected or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError(f"Unexpected distribution contents or symlink: {actual ^ expected}")
    if not installed and (root / "webfonts" / CSS).read_bytes() != web_css().encode():
        raise ValueError("Invalid web stylesheet. Run make build.")
    return sorted(root / p for p in expected)


if __name__ == "__main__":
    sync(write=True)
