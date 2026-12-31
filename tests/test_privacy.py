"""Exercise publication gates with synthetic leaks and nearby controls.

Run with make test or python -m pytest tests/test_privacy.py.
"""

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from fontTools.ttLib import TTFont
from privacy import IDENTITY, check_file, check_identity, check_text, terms

DENIED = ("fixture-person",)


@pytest.mark.parametrize(
    "value",
    [
        "/" + "Users/example/checkout",
        "file:" + "///volume/test",
        "C:" + r"\profiles\example",
        "%25" + "2Fhome%252Fuser",
        "&#" + "47;tmp&#47;checkout",
        "host." + "local",
        "Fixture-Person",
        r"Fixture\u002dPerson",
        "123@" + "users.noreply.github.com",
    ],
)
def test_local_identifiers(value):
    with pytest.raises(ValueError, match="Private"):
        check_text(value, DENIED)
    check_text("https://example.org/files/fixture.html", DENIED)


def test_identity():
    check_identity(IDENTITY + " 0 +0000")
    with pytest.raises(ValueError):
        check_identity("Example <qa@example.org> 0 +0000")


def test_github_attribution():
    mailbox = "123+sample-user@" + "users.noreply.github.com"
    check_identity(f"sample-user <{mailbox}> 0 +0000")
    check_identity("GitHub <noreply@github.com> 0 +0000", committer=True)
    bot = "dependabot[bot] <49699333+dependabot[bot]@" + "users.noreply.github.com> 0 +0000"
    check_identity(bot, github_author=True)
    with pytest.raises(ValueError):
        check_identity(bot)
    for invalid in [f"Full Name <{mailbox}>", f"other <{mailbox}>", "sample-user <qa@example.org>"]:
        with pytest.raises(ValueError):
            check_identity(invalid + " 0 +0000")
    with pytest.raises(ValueError):
        check_text(mailbox, ())


def test_integrated_rebase_identity():
    email = "123+sample@" + "users.noreply.github.com"
    author = f"sample <{email}> 1 +0000"
    rebased = f"Sam <{email}> 2 +0000"
    check_identity(author)
    check_identity(rebased, committer=True, integrated_author=author)
    with pytest.raises(ValueError):
        check_identity(rebased, committer=True)
    with pytest.raises(ValueError):
        check_identity(rebased.replace("123+", "124+"), committer=True, integrated_author=author)


def test_policy_missing_or_empty(tmp_path, monkeypatch):
    path = tmp_path / "policy"
    monkeypatch.setenv("CORA_PRIVACY_FILE", str(path))
    with pytest.raises(FileNotFoundError):
        terms()
    path.write_text("")
    with pytest.raises(ValueError):
        terms()


def test_archive_entries():
    for name, data in [
        ("safe.txt", b"safe"),
        ("Fixture-person.txt", b"safe"),
        ("safe.txt", b"fixture-person"),
    ]:
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.writestr(name, data)
        if name == "safe.txt" and data == b"safe":
            check_file("release.zip", stream.getvalue(), DENIED)
        else:
            with pytest.raises(ValueError):
                check_file("release.zip", stream.getvalue(), DENIED)


def test_font_metadata():
    source = next(Path("fonts/variable").glob("*.ttf"))
    check_file(source.name, source.read_bytes(), DENIED)
    with TTFont(source) as font:
        font["name"].setName("Fixture-Person", 9, 3, 1, 0x409)
        stream = BytesIO()
        font.flavor = "woff2"
        font.save(stream)
    with pytest.raises(ValueError):
        check_file("test.woff2", stream.getvalue(), DENIED)
