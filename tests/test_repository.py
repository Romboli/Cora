"""Challenge repository checks with isolated invalid inputs and valid controls.

Run via make push-check or the full release tests.
"""

from graphlib import CycleError
from pathlib import Path

import pytest
from audit import findings
from repository import architecture, local_links, verify_path


def test_structure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("scripts").mkdir()
    for file in [
        "scripts/example (1).py",
        "scripts/token.bin",
        ".env",
        "temp.py",
        "scripts/nul.py",
    ]:
        p = Path(file)
        p.write_bytes(b"\0" if "nul" in file else b"data")
        with pytest.raises(ValueError):
            verify_path(p)
    page = Path("README.md")
    page.write_text("# Usage")
    verify_path(page)
    assert local_links(page, "[Usage](#usage)", {page}) == {page}
    for link in ["#stale", "missing.md", "../outside", "scripts/nul.py"]:
        with pytest.raises(ValueError):
            local_links(page, f"[link]({link})", {page})


def test_boundaries():
    architecture({"build": {"metadata"}, "metadata": set()}, set())
    with pytest.raises(CycleError):
        architecture({"a": {"b"}, "b": {"a"}}, set())
    for bad in ("proof", "test_tools"):
        with pytest.raises(ValueError):
            architecture({"build": {bad}}, {"test_tools"})


def test_advisory_changes():
    issue = {"id": "CVE-2026-137940", "fix_versions": []}
    dep = {"name": "pillow", "version": "13.0.0", "vulns": [issue]}
    report = {"dependencies": [dep]}
    assert not list(findings(report))
    for key, value in [("fix_versions", ["14"]), ("id", "NEW")]:
        with pytest.MonkeyPatch.context() as patch:
            patch.setitem(issue, key, value)
            assert list(findings(report))
    dep["version"] = "14"
    assert list(findings(report))
    with pytest.raises(ValueError):
        list(findings({"dependencies": [{"name": "unknown", "skip_reason": "offline"}]}))


def test_push_protection():
    import subprocess

    for ref in ("refs/heads/main", "refs/tags/v1.122"):
        for new in ("0" * 40, "2" * 40):
            blocked = subprocess.run(
                ["scripts/push.sh", "origin"],
                input=f"HEAD {new} {ref} {'1' * 40}\n",
                text=True,
                capture_output=True,
            )
            assert blocked.returncode == 1 and (
                "immutable" in blocked.stderr or "pull request" in blocked.stderr
            )
    blocked = subprocess.run(
        ["scripts/push.sh", "origin"],
        input=f"(delete) {'0' * 40} refs/heads/obsolete {'1' * 40}\n",
        text=True,
        capture_output=True,
    )
    assert blocked.returncode == 1 and "unverified" in blocked.stderr
