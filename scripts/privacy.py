"""Block private metadata in Git inputs and packaged outputs.

Run through the commit hooks, make check and make release. The private
publisher also checks the full exported history before any network transfer.
"""

import base64
import html
import os
import re
import subprocess
import sys
import unicodedata
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile

from fontTools.ttLib import TTFont

IDENTITY = "Romboli <cora@romboli.invalid>"
LOCAL = re.compile(
    r"(?i)file:/{2}|(?:^|[\s'\x22(=<>])(?:[a-z]:/|//[\w.-]+/|~/|"
    r"/(?:users|home|private|var|volumes|tmp|library|opt|mnt|applications|system|root)/)"
    r"|\b[\w.-]+[.]local\b|@users[.]noreply[.]github[.]com"
)
FONT = re.compile(rb"data:font/woff2;base64,([a-zA-Z0-9+/=]+)")


def git(*args):
    return subprocess.check_output(["git", *args])


def terms():
    policy = os.environ.get("CORA_PRIVACY_FILE")
    if not policy:
        local = Path(".git/cora-privacy")
        if not local.exists():
            return ()
        policy = str(local)
    words = Path(policy).read_text().splitlines()
    if not words or any(len(w.strip()) < 4 for w in words):
        raise ValueError("Invalid local privacy policy")
    return tuple(w.strip().casefold() for w in words)


def check_text(text, denied):
    text = unicodedata.normalize("NFKC", text).replace("\x00", "")
    for _ in range(3):
        clean = html.unescape(unquote(text))
        if clean == text:
            break
        text = clean
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)
    text = text.replace("\\/", "/").replace("\\", "/").casefold()
    if LOCAL.search(text) or any(word in text for word in denied):
        raise ValueError("Private identity or local path detected")


def check_file(name, data, denied, depth=0):
    check_text(name, denied)
    if name.endswith(".zip"):
        if depth >= 2:
            raise ValueError("Unexpected nested archive")
        with ZipFile(BytesIO(data)) as archive:
            if archive.comment or len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("Unexpected archive metadata")
            for entry in archive.infolist():
                path = Path(entry.filename)
                if path.is_absolute() or ".." in path.parts or entry.comment or entry.extra:
                    raise ValueError("Unsafe ZIP entry")
                check_file(entry.filename, archive.read(entry), denied, depth + 1)
    elif name.endswith((".ttf", ".woff2")):
        with TTFont(BytesIO(data)) as font:
            for record in font["name"].names:
                check_text(record.toUnicode(), denied)
            if getattr(font.flavorData, "metaData", None) or getattr(
                font.flavorData, "privData", None
            ):
                raise ValueError("Unexpected webfont metadata")
    elif name.endswith(".png"):
        from PIL import Image

        with Image.open(BytesIO(data)) as image:
            if set(image.info) - {"dpi", "gamma", "srgb", "chromaticity"}:
                raise ValueError("Unexpected image metadata")
            image.verify()
    else:
        if name.endswith(".html"):
            for match in FONT.finditer(data):
                check_file("embedded.woff2", base64.b64decode(match[1], validate=True), denied)
            data = FONT.sub(b"", data)
        check_text(data.decode("utf-8"), denied)


def check_assets(root):
    denied = terms()
    for file in root.iterdir():
        if file.is_symlink() or not file.is_file():
            raise ValueError("Unexpected asset")
        check_file(file.name, file.read_bytes(), denied)


def check_identity(line, *, committer=False, github_author=False, integrated_author=None):
    identity = line.rsplit(" ", 2)[0]
    if identity == IDENTITY or (committer and identity == "GitHub <noreply@github.com>"):
        return
    if github_author and identity == (
        "dependabot[bot] <49699333+dependabot[bot]@" + "users.noreply.github.com>"
    ):
        return
    # GitHub rebase uses the profile display name for the committer on protected main.
    if committer and integrated_author and re.fullmatch(r"[A-Za-z0-9-]{1,39} <[^<>]+>", identity):
        mailbox = integrated_author.rsplit(" ", 2)[0].split(" <")[-1]
        if mailbox.endswith("@" + "users.noreply.github.com>") and identity.endswith(
            " <" + mailbox
        ):
            return
    if not re.fullmatch(
        r"([A-Za-z0-9][A-Za-z0-9-]{0,38}) <[1-9][0-9]*\+\1@users[.]noreply[.]github[.]com>",
        identity,
    ):
        raise ValueError("Use the GitHub login and matching ID-based noreply address")


def check_tree(tree, seen, denied):
    paths = git("ls-tree", "-rz", tree).decode().split("\0")
    files = {}
    for row in filter(None, paths):
        meta, name = row.split("\t", 1)
        mode, kind, oid = meta.split()
        if mode not in {"100644", "100755"} or kind != "blob":
            raise ValueError("Unsupported Git entry")
        check_text(name, denied)
        key = (oid, Path(name).suffix)
        if key not in seen:
            files[key] = name
            seen.add(key)
    if not files:
        return
    objects = subprocess.check_output(
        ["git", "cat-file", "--batch"], input="".join(k[0] + "\n" for k in files).encode()
    )
    stream = BytesIO(objects)
    for (oid, _), name in files.items():
        actual, kind, size = stream.readline().split()
        if actual.decode() != oid or kind != b"blob":
            raise ValueError("Unexpected Git object")
        check_file(name, stream.read(int(size)), denied)
        if stream.read(1) != b"\n":
            raise ValueError("Truncated Git object")


def check_history(head, *exclude):
    denied = terms()
    seen: set[tuple[str, str]] = set()
    main = "refs/remotes/origin/main"
    integrated = (
        set(git("rev-list", main).decode().splitlines())
        if git("branch", "-r", "--list", "origin/main")
        else set()
    )
    for commit in git("rev-list", head, *exclude).decode().splitlines():
        raw = git("cat-file", "commit", commit).decode()
        headers, message = raw.split("\n\n", 1)
        github = "\ncommitter GitHub <noreply@github.com> " in headers
        author = None
        for line in headers.replace("\n ", " ").split("\n"):
            kind, value = line.split(" ", 1)
            if kind in {"author", "committer"}:
                check_identity(
                    value,
                    committer=kind == "committer",
                    github_author=github and kind == "author",
                    integrated_author=author if commit in integrated else None,
                )
                if kind == "author":
                    author = value
            elif github and kind == "gpgsig" and value.startswith("-----BEGIN PGP SIGNATURE-----"):
                continue
            elif kind not in {"parent", "tree"}:
                raise ValueError("Unexpected commit metadata")
        check_text(message, denied)
        check_tree(commit, seen, denied)


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["index"]:
            check_tree(git("write-tree").decode().strip(), set(), terms())
        case ["message", file]:
            for field in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
                check_identity(git("var", field).decode().strip())
            check_text(Path(file).read_text(), terms())
        case ["outgoing", target, head]:
            if not terms():
                sys.exit("Missing local publication policy")
            check_text(target, terms())
            if git("cat-file", "-t", head).strip() != b"commit":
                sys.exit("Only direct commit references are allowed")
            check_history(head)
        case ["history", ref]:
            check_history(ref)
        case ["assets", folder]:
            check_assets(Path(folder))
        case _:
            sys.exit("Expected index, message FILE, history REF or assets DIRECTORY")
