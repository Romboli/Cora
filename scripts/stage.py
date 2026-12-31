"""Stage an offline Google Fonts candidate for the release checks.

Run make subsets to compile and stage the current family. No files are published.
"""

import shutil
from pathlib import Path

import yaml
from fontbakery.fonts_public_pb2 import FamilyProto
from fontTools.ttLib import TTFont
from google.protobuf import text_format
from outputs import staging, install, confined
from metadata import DOCS, identifier, distribution, FAMILY, NAME, PS, sync

WORK = Path("Build/work")
STAGE = WORK / "preflight/ofl" / PS.lower()


def stage():
    sync()
    if confined(STAGE) != WORK / "preflight/ofl" / identifier(NAME).lower():
        raise ValueError(STAGE)
    distribution(Path("fonts"))
    settings = FAMILY["googlefonts"]
    family = FamilyProto(
        name=NAME,
        designer=FAMILY["designer"],
        license="OFL",
        date_added=settings["staging_date"],
    )
    family.source.repository_url = FAMILY["repository"]
    family.category.append(settings["category"])
    family.subsets.extend(settings["subsets"])
    article = DOCS
    files = {"OFL.txt": "OFL.txt"}
    for filename in ("ARTICLE.en_us.html", "Specimen.png"):
        files[str(article / filename)] = "article/" + filename
    for src in sorted(Path("fonts/variable").glob("*.ttf"), key=lambda p: "Italic" in p.name):
        files[str(src)] = src.name
        with TTFont(src) as font:
            if not family.axes:
                for axis in font["fvar"].axes:
                    family.axes.add(
                        tag=axis.axisTag, min_value=axis.minValue, max_value=axis.maxValue
                    )
            name = font["name"].getDebugName
            family.fonts.add(
                name=NAME,
                style="italic" if font["head"].macStyle & 2 else "normal",
                weight=font["OS/2"].usWeightClass,
                filename=src.name,
                post_script_name=name(6),
                full_name=name(4),
                copyright=name(0),
            )
    if not family.fonts:
        raise ValueError("No variable fonts found. Run make build.")
    with staging() as tmp:
        dest = tmp / STAGE.name
        (dest / "article").mkdir(parents=True)
        for source, destination in files.items():
            shutil.copyfile(source, dest / destination)
        (dest / "METADATA.pb").write_text(text_format.MessageToString(family))
        (dest / "upstream.yaml").write_text(yaml.safe_dump({"branch": "main", "files": files}))

        install({STAGE: dest})


if __name__ == "__main__":
    stage()
