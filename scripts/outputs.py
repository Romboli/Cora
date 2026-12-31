"""Stage generated outputs before installation.

Used by make build, metadata, subsets and release. Write only inside the yielded directory.
"""

from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile


def confined(path):
    path = Path(path)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"Invalid output path: {path}")
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"Refusing linked output: {path}")
    return path


@contextmanager
def staging():
    root = confined("Build/work")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        yield Path(tmp)


def install(changes):
    """Keep originals until all replacements succeed, including multi-file updates."""
    for dest, src in changes.items():
        confined(dest)
        if not src.exists():
            raise FileNotFoundError(src)
    backup = Path(tempfile.mkdtemp(dir=confined("Build/work")))
    moved = []
    try:
        for index, (dest, src) in enumerate(changes.items()):
            dest.parent.mkdir(parents=True, exist_ok=True)
            old = backup / str(index) if dest.exists() else None
            moved.append((dest, old, src))
            if old:
                dest.replace(old)
            src.replace(dest)
    except BaseException:
        for dest, old, src in reversed(moved):
            if old and not old.exists():
                continue
            if dest.exists():
                dest.replace(src)
            if old:
                old.replace(dest)
        shutil.rmtree(backup)
        raise
    shutil.rmtree(backup)


def write_files(contents):
    with staging() as tmp:
        changes = {}
        for i, (dest, data) in enumerate(contents.items()):
            staged = tmp / str(i)
            staged.write_bytes(data)
            changes[dest] = staged
        install(changes)


def clean():
    root = confined("Build/work")
    if root.exists():
        shutil.rmtree(root)
