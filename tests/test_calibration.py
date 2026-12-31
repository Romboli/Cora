"""Check variable build decisions with synthetic changes during make test."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest
from fontTools.ttLib import TTFont
from fontTools.varLib.models import normalizeValue

import variable


def test_extra_named_weight(tmp_path):
    for path in Path("fonts/variable").glob("*.ttf"):
        font = TTFont(path)
        del font["avar"]
        instances = font["fvar"].instances
        extra = deepcopy(instances[0])
        instances.append(extra)
        with pytest.raises(ValueError, match="named weights"):
            variable.weight_axis(font)
        extra.coordinates["wght"] = 350
        variable.calibrate(font, tmp_path / "ink.json")
        mapping = font["avar"].segments["wght"]
        for instance in instances:
            anchor = normalizeValue(instance.coordinates["wght"], (300, 400, 800))
            assert mapping[anchor] == anchor
        assert list(mapping.values()) == sorted(set(mapping.values()))


def test_overlap_cache(tmp_path, monkeypatch):
    path = next(Path("fonts/variable").glob("*.ttf")).resolve()
    monkeypatch.chdir(tmp_path)
    cache = Path("Build/work")
    cache.mkdir(parents=True)
    cli = tmp_path / "fontspector"
    cli.write_bytes(b"first")
    cli.chmod(0o700)
    monkeypatch.setenv("FONTSPECTOR", str(cli))
    run = Mock()
    monkeypatch.setattr(variable.subprocess, "run", run)

    def build():
        variable.overlap_flags(TTFont(path), "Roman", cache)
        return run.call_count

    assert build() == 1
    assert build() == 1
    cli.write_bytes(b"second")
    assert build() == 2
    monkeypatch.setattr(variable, "OVERLAP_SCHEMA", variable.OVERLAP_SCHEMA + 1)
    assert build() == 3
