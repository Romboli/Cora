"""Check tracked inputs, local documentation and Python boundaries.

Called by make lint. The Git index defines which paths belong to the project.
"""

import ast
import json
import re
import subprocess
import sys
import tomllib
from graphlib import TopologicalSorter
from importlib.metadata import packages_distributions
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from metadata import DOCS, PS, sync

REFERENCES = {
    Path("tests/data/identity.png"),
    DOCS / "Specimen.png",
    *(Path(f"fonts/variable/{PS}{style}[wght].ttf") for style in ("", "-Italic")),
}
SOURCE = {".glif", ".plist", ".fea", ".designspace", ".toml", ".sh"}
ALLOWED = {
    "sources": SOURCE,
    "scripts": {".py", ".sh", ".html", ".mk"},
    "tests": {".py", ".swift", ".cjs", ".json", ".txt"},
    "documentation": {".html", ".md"},
    ".github": {".yml", ".yaml"},
}
ROOT = set(
    "Makefile Brewfile LICENSE AUTHORS.txt CONTRIBUTORS.txt OFL.txt AGENTS.md README.md .gitignore .editorconfig .prettierrc.json .node-version .python-version .pre-commit-config.yaml fontbakery.yaml project.toml pyproject.toml package.json package-lock.json requirements.in requirements.txt requirements-tools.txt".split()
)


def verify_path(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    if path in REFERENCES:
        return
    if (
        str(path) not in ROOT and path.suffix not in ALLOWED.get(path.parts[0], set())
    ) or re.search(
        r"(?i)(?:\(\d+\)|(?:^|[_. -])(?:copy|backup|bak|old|tmp)(?:[_. -]|$))", path.name
    ):
        raise ValueError(f"Unreviewed file or backup: {path}")
    if path.stat().st_size > 1024 * 1024 or b"\0" in path.read_bytes()[:8192]:
        raise ValueError(f"Large or binary input: {path}")


def local_links(page: Path, text: str, files: set[Path]) -> set[Path]:
    result = set()
    for block in MarkdownIt().parse(text):
        for token in block.children or []:
            if token.type not in {"image", "link_open"}:
                continue
            href = token.attrGet("href") or token.attrGet("src") or ""
            url = urlsplit(str(href))
            if url.scheme or url.netloc:
                continue
            target = (
                (page.parent / unquote(url.path)).resolve().relative_to(Path.cwd())
                if url.path
                else page
            )
            if target not in files and not any(p.is_relative_to(target) for p in files):
                raise ValueError(f"Broken link in {page}: {href}")
            if url.fragment and target.suffix == ".md":
                headings = re.findall(r"^#+ +(.+)$", target.read_text(), re.M)
                if unquote(url.fragment) not in {
                    re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings
                }:
                    raise ValueError(f"Missing heading in {page}: {href}")
            result.add(target)
    return result


def dependencies(imports: set[str]) -> None:
    direct = {
        canonicalize_name(Requirement(s).name)
        for s in Path("requirements.in").read_text().splitlines()
        if s.strip()
    }
    owners = packages_distributions()
    used = {"fontmake", "ruff"}  # Invoked as commands.
    for module in imports - sys.stdlib_module_names:
        candidates = {canonicalize_name(p) for p in owners.get(module, [])} & direct
        if not candidates:
            raise ValueError(f"Undeclared import: {module}")
        used.update(candidates)
    if direct - used:
        raise ValueError(f"Unused direct dependencies: {direct - used}")


def architecture(graph: dict[str, set[str]], tests: set[str]) -> None:
    for name, imports in graph.items():
        if name not in tests and imports & tests:
            raise ValueError(f"{name} imports test helpers: {imports & tests}")
        if name in {"metadata", "outputs", "build", "variable"} and imports & {
            "presentation",
            "proof",
            "documentation",
            "qa_summary",
        }:
            raise ValueError(f"{name} depends on presentation")
    list(TopologicalSorter(graph).static_order())


def check(files: set[Path]) -> None:
    modules = {p.stem for p in files if p.suffix == ".py"}
    graph = {}
    external: set[str] = set()
    pages = {p for p in files if p.suffix == ".md"}
    links = {}
    tasks = set(re.findall(r"^([a-z-]+):", Path("scripts/tasks.mk").read_text(), re.M))
    for path in sorted(files):
        verify_path(path)
        if path in REFERENCES:
            continue
        text = path.read_text()
        if re.search(r"^(?:<<<<<<< |=======\s*$|>>>>>>> )", text, re.M):
            raise ValueError(f"Conflict marker in {path}")
        if path.suffix == ".py":
            tree = ast.parse(text, filename=str(path))
            if not ast.get_docstring(tree):
                raise ValueError(f"Missing module description: {path}")
            imports: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.update(a.name.split(".")[0] for a in node.names)
                if isinstance(node, ast.ImportFrom) and node.module:
                    imports.add(node.module.split(".")[0])
            graph[path.stem] = imports & modules
            external.update(imports - modules)
        elif path.suffix == ".md":
            links[path] = local_links(path, text, files)
            for task in re.findall(r"`make ([a-z-]+)", text):
                if task not in tasks:
                    raise ValueError(f"Unknown make target in {path}: {task}")
        elif path.suffix == ".toml":
            tomllib.loads(text)
        elif path.suffix == ".json":
            json.loads(text)
        elif path.suffix in {".yml", ".yaml"}:
            yaml.safe_load(text)
    reached = {Path("README.md")}
    pending = list(reached)
    while pending:
        new = (links[pending.pop()] & pages) - reached
        reached.update(new)
        pending.extend(new)
    if pages - reached:
        raise ValueError(f"Unlinked pages: {pages - reached}")
    architecture(graph, {p.stem for p in files if p.parts[0] == "tests" and p.suffix == ".py"})
    dependencies(external)
    sync()


if __name__ == "__main__":
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    check({Path(p) for p in tracked if p})
