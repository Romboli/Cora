#!/bin/bash
# Prepare the local and CI toolchain. Run make setup from the checkout root.
set -euo pipefail

version=1.9.3

python_version=$(cat .python-version)
node_version=$(cat .node-version)
if [[ $(uname -s) != Darwin || $(node -p 'process.versions.node.split(".")[0]') != "$node_version" ]]; then
    echo "Expected macOS and Node $node_version." >&2
    exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
    "python$python_version" -m venv .venv
fi
.venv/bin/python -c 'import sys; sys.exit(".".join(map(str,sys.version_info[:2])) != sys.argv[1])' "$python_version" || {
    echo "Use Python $python_version in .venv." >&2
    exit 1
}
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
(
    case "$(uname -m)" in
      arm64) arch=aarch64; digest=591189a77cf60ed364100deb7ec8bccab3701378ca975cd749b4ae6aa3dcf5c4 ;;
      x86_64) arch=x86_64; digest=dcd83b9efab2d32707701590dd53331480c0e262e9c78013e233781a729fe1b4 ;;
      *) exit 1 ;;
    esac
    cd "$work"
    curl -fsSL --retry 3 "https://github.com/fonttools/fontspector/releases/download/fontspector-v$version/fontspector-$version-$arch-apple-darwin.tar.gz" -o fs.tar.gz
    echo "$digest  fs.tar.gz" | shasum -a 256 -c -
    mkdir -p fs-bin
    tar -xzf fs.tar.gz --strip-components=1 -C fs-bin
)
install -m 755 "$work/fs-bin/fontspector" "$work/verified"
mv -f "$work/verified" .venv/bin/fontspector
brew bundle --no-upgrade --file=Brewfile
if [[ ! -x .tools/bin/python ]]; then
    "python$python_version" -m venv .tools
fi
.tools/bin/python -m pip install --disable-pip-version-check -r requirements-tools.txt
npm ci --ignore-scripts --no-audit --no-fund
node_modules/.bin/playwright install webkit

if [[ -z ${CI:-} ]] && git rev-parse --git-dir >/dev/null 2>&1; then
    hook=$(git rev-parse --git-path hooks/commit-msg)
    if [[ -L "$hook" && $(readlink "$hook") == ../../scripts/commits.py ]]; then
        unlink "$hook"
    fi
    .tools/bin/pre-commit install
    push=$(git rev-parse --git-path hooks/pre-push)
    if [[ ! -e "$push" && ! -L "$push" ]]; then
        ln -s "$PWD/scripts/push.sh" "$push"
    elif [[ ! "$push" -ef scripts/push.sh ]]; then
        echo "Existing pre-push hook preserved. Chain scripts/push.sh before pushing." >&2
        exit 1
    fi
fi
